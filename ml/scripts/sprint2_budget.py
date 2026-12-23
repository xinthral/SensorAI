"""Sprint 2 budget test. Opens two real games on flat worlds and closes them afterwards.

Usage: uv run python scripts/sprint2_budget.py [--steps 10000]
"""

import argparse
import faulthandler
import os
import random
import signal
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sensorai.bridge import Bridge, BridgeError
from sensorai.v0 import sensorai_pb2 as pb

MOD = Path(__file__).resolve().parents[2] / "mod"
GAMES = {"A": 5561, "B": 5562}
TICKS_PER_STEP = 4
RESET_TICKS = 10  # when the terrain is already loaded
REPEAT_STEPS = 500
REPLY_TIMEOUT = 30
SILENCE_LIMIT = 5  # seconds; set for game B in mod/build.gradle


def progress(text: str) -> None:
    print(f"[{time.strftime('%X')}] {text}", file=sys.stderr, flush=True)


def random_action(rng: random.Random) -> pb.Action:
    return pb.Action(
        move=rng.choice([0, 1, 1, 2]),
        strafe=rng.randrange(3),
        jump=rng.random() < 0.3,
        sneak=rng.random() < 0.1,
        sprint=rng.random() < 0.3,
        mouse_x=rng.uniform(-30, 30),
        mouse_y=rng.uniform(-10, 10),
    )


def trajectory(bridge: Bridge) -> list[tuple]:
    rng = random.Random(1)
    bridge.reset()
    states = []
    for _ in range(REPEAT_STEPS):
        reply = bridge.step(random_action(rng))
        t = reply.telemetry
        if t.client_tick != t.server_tick:
            raise SystemExit(f"tick drift: client {t.client_tick}, server {t.server_tick}")
        states.append((t.x, t.y, t.z, reply.observation.body.health))
    return states


def check_repeatability(a: Bridge, b: Bridge) -> tuple[bool, str]:
    with ThreadPoolExecutor() as pool:
        first, second = pool.map(trajectory, (a, b))
    for i, (x, y) in enumerate(zip(first, second, strict=True)):
        if x != y:
            return False, f"differs from step {i}: {x} vs {y}"
    lowest = min(s[3] for s in first)
    moved = max(abs(s[0] - first[0][0]) + abs(s[2] - first[0][2]) for s in first)
    if lowest == 20 or moved < 1:
        return False, f"test proved nothing: lowest health {lowest}, moved {moved:.1f}"
    return True, f"{REPEAT_STEPS} steps identical; lowest health {lowest}, moved {moved:.1f} blocks"


def check_long_run(bridge: Bridge, steps: int) -> dict[str, tuple[bool, str]]:
    rng = random.Random(2)
    last = bridge.reset().telemetry.client_tick
    drifted, overhead, queue, game = 0, [], [], []
    started = time.perf_counter()
    for i in range(steps):
        action = random_action(rng)
        sent = time.perf_counter_ns()
        reply = bridge.step(action)
        total = time.perf_counter_ns() - sent
        t = reply.telemetry
        drifted += t.client_tick != t.server_tick or t.client_tick - last != TICKS_PER_STEP
        last = t.client_tick
        overhead.append((total - reply.game_nanos - reply.queue_nanos) / 1e6)
        queue.append(reply.queue_nanos / 1e6)
        game.append(reply.game_nanos / 1e6)
        if reply.dead:
            raise SystemExit(f"died at step {i}; the run is not valid")
    speed = steps / (time.perf_counter() - started)
    median = statistics.median
    p99 = statistics.quantiles(overhead, n=100)[98]
    return {
        "1 Tick drift": (drifted == 0, f"{drifted} bad steps out of {steps}; {last} ticks each"),
        "2 Bridge overhead": (
            median(overhead) <= 2,
            f"median {median(overhead):.2f} ms, p99 {p99:.2f} ms "
            f"(per step: game {median(game):.2f} ms, waiting for a frame {median(queue):.2f} ms)",
        ),
        "5 Speed": (speed >= 25, f"{speed:.1f} decisions/s"),
    }


def check_silence(bridge: Bridge) -> tuple[bool, str]:
    """An agent that stops answering is dropped, the world stays frozen, and it can come back."""
    before = bridge.reset().telemetry.client_tick
    time.sleep(SILENCE_LIMIT + 2)
    try:
        bridge.step(pb.Action())
        return False, "still connected after the time limit"
    except BridgeError:
        pass
    with Bridge(GAMES["B"], reply_timeout=REPLY_TIMEOUT) as again:
        ran = again.reset().telemetry.client_tick - before
    return (
        ran == RESET_TICKS,
        f"dropped after {SILENCE_LIMIT} s; {ran} ticks ran until the next reset",
    )


def check_recovery(port: int) -> tuple[bool, str]:
    victim = subprocess.Popen(
        [sys.executable, __file__, "--victim", str(port)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        for _ in range(50):
            line = victim.stdout.readline()
            if not line:
                return False, "the process to be killed ended by itself"
    finally:
        victim.kill()
    rest = [n for n in victim.stdout.read().split("\n")[:-1] if n]
    last_tick = int(rest[-1] if rest else line)
    victim.wait()
    time.sleep(2)  # an unfrozen game would run about 40 ticks
    with Bridge(port, reply_timeout=REPLY_TIMEOUT) as bridge:
        ran = bridge.reset().telemetry.client_tick - last_tick
        for _ in range(100):
            t = bridge.step(pb.Action(move=1)).telemetry
        # At most: the step in flight when it was killed, then the reset.
        ok = ran <= TICKS_PER_STEP + RESET_TICKS and t.client_tick == t.server_tick
    return ok, f"new episode ran 100 steps; {ran} ticks from the kill to the end of the reset"


def run_victim(port: int) -> None:
    with Bridge(port) as bridge:
        bridge.reset()
        while True:
            print(bridge.step(pb.Action(move=1)).telemetry.client_tick, flush=True)


def log_file(name: str) -> Path:
    return MOD / "run" / f"bridge{name}" / "logs" / "latest.log"


def read_log(name: str) -> str:
    path = log_file(name)
    return path.read_text(errors="replace") if path.exists() else ""


def wait_for_log(name: str, text: str, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while text not in read_log(name):
        if time.monotonic() > deadline:
            raise SystemExit(f"game {name} never logged {text!r}")
        time.sleep(0.5)


def stop_game(name: str) -> None:
    pid_file = MOD / "run" / f"bridge{name}" / "sensorai.pid"
    if pid_file.exists():
        try:
            os.kill(int(pid_file.read_text()), signal.SIGTERM)
        except OSError:
            pass  # already gone
        pid_file.unlink()


def main(steps: int) -> int:
    # If something hangs, show where. A normal run takes well under this per 10,000 steps.
    faulthandler.dump_traceback_later(90 + steps / 25)
    for name in GAMES:
        (MOD / "run" / f"bridge{name}" / "sensorai.pid").unlink(missing_ok=True)
        log_file(name).unlink(missing_ok=True)  # an old log would look like a loaded world
    gradle = str(MOD / ("gradlew.bat" if os.name == "nt" else "gradlew"))
    log_path = MOD / "build" / "sprint2-games.log"
    log_path.parent.mkdir(exist_ok=True)
    results = {}
    progress("starting two games")
    with log_path.open("w") as log:
        command = [gradle, "runBridgeA", "runBridgeB", "--continue", "--console=plain"]
        # Without its own stdin, Gradle would read ours and block other programs that share it.
        games = subprocess.Popen(
            command, cwd=MOD, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT
        )
        try:
            # B pauses itself before its agent connects, as a game that loses focus would.
            wait_for_log("A", "joined the game", 180)
            wait_for_log("B", "Saving and pausing game", 60)
            with Bridge(GAMES["A"], reply_timeout=REPLY_TIMEOUT) as a:
                with Bridge(GAMES["B"], reply_timeout=REPLY_TIMEOUT) as b:
                    progress("repeatability; game B was paused")
                    results["4 Repeatability"] = check_repeatability(a, b)
                    progress("silent agent")
                    results["- Silent agent"] = check_silence(b)
                stop_game("B")
                progress(f"long run, {steps} steps")
                results |= check_long_run(a, steps)
            progress("recovery")
            results["3 Recovery"] = check_recovery(GAMES["A"])
        finally:
            progress("closing the games")
            for name in GAMES:
                stop_game(name)
            games.wait(timeout=60)
    for name, (ok, detail) in sorted(results.items()):
        print(f"{'PASS' if ok else 'MISS'}  {name}: {detail}")
    return 0 if all(ok for ok, _ in results.values()) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=10_000)
    parser.add_argument("--victim", type=int, help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.victim:
        run_victim(options.victim)
    sys.exit(main(options.steps))
