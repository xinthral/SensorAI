"""Sprint 3 budget test: several games on normal terrain with mobs.

Usage:
  uv run python scripts/sprint3_budget.py sweep                compare numbers of games
  uv run python scripts/sprint3_budget.py soak --games 4       long run; 60 minutes by default
"""

import argparse
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

import psutil
from budget_common import progress, random_action, report

from sensorai.bridge import Bridge
from sensorai.games import DEFAULT_HEAP_MB, Game, export_launch
from sensorai.v0 import sensorai_pb2 as pb

FIRST_PORT = 5571
COUNTS = (1, 2, 4, 6, 8)
SWEEP_SECONDS = 15
SAMPLE_SECONDS = 30
EPISODE_STEPS = 3000
REPLY_TIMEOUT = 30
FIRST_RESET_TIMEOUT = 180
GB = 1024**3


class Players:
    """Steps a group of games together, the way training will: all send, then all reply."""

    def __init__(self, bridges: list[Bridge], seed: int):
        self.bridges = bridges
        self.rng = random.Random(seed)
        self.ages = [0] * len(bridges)
        self.deaths = self.steps = self.drift = 0
        self.slowest = 0.0
        self.game_ms: list[float] = []

    def step(self) -> None:
        started = time.perf_counter()
        for bridge in self.bridges:
            bridge.send_step(random_action(self.rng))
        replies = [bridge.receive_step() for bridge in self.bridges]
        for i, reply in enumerate(replies):
            t = reply.telemetry
            self.steps += 1
            self.ages[i] += 1
            self.game_ms.append(reply.game_nanos / 1e6)
            self.drift += t.client_tick != t.server_tick
            self.deaths += reply.dead
            self.on_reply(reply)
            if reply.dead:
                self.on_death(self.bridges[i])
            if reply.dead or self.ages[i] >= EPISODE_STEPS:
                self.on_reset(self.bridges[i].reset())
                self.ages[i] = 0
        self.slowest = max(self.slowest, time.perf_counter() - started)

    def on_reply(self, reply: pb.StepReply) -> None:
        pass

    def on_death(self, bridge: Bridge) -> None:
        pass

    def on_reset(self, reply: pb.ResetReply) -> None:
        pass

    def run(self, seconds: float) -> float:
        """Returns decisions per second in total."""
        before, started = self.steps, time.perf_counter()
        while (elapsed := time.perf_counter() - started) < seconds:
            self.step()
        return (self.steps - before) / elapsed


def start(stack: ExitStack, count: int, heap_mb: int, mods: str | None, **settings):
    games = []
    for i in range(count):
        properties = {"testWorld": 1000 + i, "testTerrain": True} | settings
        game = Game(f"budget{i}", FIRST_PORT + i, properties, heap_mb, mods)
        games.append(stack.enter_context(game))
    progress(f"loading {count} worlds")
    # Load everything before the first reset: a game left waiting mid-episode drops its agent.
    for game in games:
        game.wait_for_log("joined the game")
    bridges = [stack.enter_context(g.connect(FIRST_RESET_TIMEOUT)) for g in games]
    with ThreadPoolExecutor(count) as pool:
        list(pool.map(Bridge.reset, bridges))
    for bridge in bridges:
        bridge.set_reply_timeout(REPLY_TIMEOUT)
    return games, bridges


def memory_gb(games: list[Game]) -> list[float]:
    return [psutil.Process(g.process.pid).memory_info().rss / GB for g in games]


def sweep(heap_mb: int, mods: str | None) -> int:
    with ExitStack() as stack:
        # The long time limit is for games left idle while fewer are measured.
        games, bridges = start(stack, max(COUNTS), heap_mb, mods, timeoutSeconds=600)
        Players(bridges, 0).run(SWEEP_SECONDS)  # let Java finish optimizing first
        for count in COUNTS:
            players = Players(bridges[:count], count)
            psutil.cpu_percent()
            speed = players.run(SWEEP_SECONDS)
            print(
                f"{count} games: {speed:6.1f} decisions/s, {speed / count:5.1f} each, "
                f"CPU {psutil.cpu_percent():.0f}%, "
                f"game {statistics.median(players.game_ms):.1f} ms per step (median), "
                f"slowest round {players.slowest * 1000:.0f} ms",
                flush=True,
            )
        print(f"memory per game: {max(memory_gb(games)):.2f} GB at most")
    return 0


def soak(count: int, minutes: float, heap_mb: int, mods: str | None) -> int:
    with ExitStack() as stack:
        games, bridges = start(stack, count, heap_mb, mods)
        players = Players(bridges, 1)
        speeds, memory = [], []
        for i in range(max(3, round(minutes * 60 / SAMPLE_SECONDS))):
            speeds.append(players.run(SAMPLE_SECONDS))
            memory.append(max(memory_gb(games)))
            if i % 10 == 0:
                progress(f"{speeds[-1]:.0f} decisions/s, {memory[-1]:.2f} GB at most")
        overall = players.steps / (len(speeds) * SAMPLE_SECONDS)
    third = len(memory) // 3
    middle, last = max(memory[third : 2 * third]), max(memory[-third:])
    return report(
        {
            "1 Speed": (overall >= 100, f"{overall:.0f} decisions/s from {count} games "
                        f"(slowest half-minute {min(speeds):.0f})"),
            "2 Memory": (max(memory) <= 4, f"{max(memory):.2f} GB in the largest game"),
            "3 Stability": (
                last <= middle * 1.1 and players.drift == 0,
                f"{minutes:g} minutes, {players.steps} steps, {players.deaths} deaths, "
                f"{players.drift} drifted; peak memory {middle:.2f} GB in the middle third, "
                f"{last:.2f} GB in the last; slowest round {players.slowest:.1f} s",
            ),
        }
    )  # fmt: skip


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["sweep", "soak"])
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--heap-mb", type=int, default=DEFAULT_HEAP_MB)
    parser.add_argument("--mods", help="extra mod jar to try, such as Lithium")
    options = parser.parse_args()
    mods = str(Path(options.mods).resolve()) if options.mods else None
    progress("building")
    export_launch()
    if options.mode == "sweep":
        sys.exit(sweep(options.heap_mb, mods))
    sys.exit(soak(options.games, options.minutes, options.heap_mb, mods))
