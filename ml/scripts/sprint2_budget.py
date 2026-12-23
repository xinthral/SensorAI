"""Sprint 2 budget test. Opens two real games on flat worlds and closes them afterwards.

Usage: uv run python scripts/sprint2_budget.py [--steps 10000]
"""

import argparse
import faulthandler
import random
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from budget_common import progress, random_action, report

from sensorai.bridge import Bridge, BridgeError
from sensorai.games import Game, export_launch
from sensorai.v0 import sensorai_pb2 as pb

TICKS_PER_STEP = 4
RESET_TICKS = 10  # when the terrain is already loaded
REPEAT_STEPS = 500
REPLY_TIMEOUT = 30
SILENCE_LIMIT = 5  # seconds, for game B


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


def check_silence(bridge: Bridge, game: Game) -> tuple[bool, str]:
    """An agent that stops answering is dropped, the world stays frozen, and it can come back."""
    before = bridge.reset().telemetry.client_tick
    time.sleep(SILENCE_LIMIT + 2)
    try:
        bridge.step(pb.Action())
        return False, "still connected after the time limit"
    except BridgeError:
        pass
    with game.connect(REPLY_TIMEOUT) as again:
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


def main(steps: int) -> int:
    # If something hangs, show where.
    faulthandler.dump_traceback_later(90 + steps / 25)
    results = {}
    progress("building")
    export_launch()
    flat = {"testWorld": 12345, "blankVision": True}
    only_b = {"testPause": True, "timeoutSeconds": SILENCE_LIMIT}
    progress("starting two games")
    with Game("budgetA", 5561, flat) as game_a:
        with Game("budgetB", 5562, flat | only_b) as game_b:
            # B pauses itself before its agent connects, as a game that loses focus would.
            game_a.wait_for_log("joined the game")
            game_b.wait_for_log("Saving and pausing game")
            with game_a.connect(REPLY_TIMEOUT) as a, game_b.connect(REPLY_TIMEOUT) as b:
                progress("repeatability; game B was paused")
                results["4 Repeatability"] = check_repeatability(a, b)
                progress("silent agent")
                results["- Silent agent"] = check_silence(b, game_b)
        with game_a.connect(REPLY_TIMEOUT) as a:
            progress(f"long run, {steps} steps")
            results |= check_long_run(a, steps)
        progress("recovery")
        results["3 Recovery"] = check_recovery(game_a.port)
    return report(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--steps", type=int, default=10_000)
    parser.add_argument("--victim", type=int, help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.victim:
        run_victim(options.victim)
    sys.exit(main(options.steps))
