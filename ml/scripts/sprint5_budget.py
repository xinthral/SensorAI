"""Sprint 5 budget test. Opens real games and closes them afterwards.

Usage:
  uv run python scripts/sprint5_budget.py events                every event is reported once
  uv run python scripts/sprint5_budget.py baselines             scores to beat, 100 episodes each
  uv run python scripts/sprint5_budget.py soak [--minutes 60]   speed, memory and stability

Reward exploits and hidden information are covered by the unit tests (check-ml.ps1).
"""

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path

import numpy as np
import psutil
from budget_common import progress, report
from sprint3_budget import GB, SAMPLE_SECONDS, memory_gb, start
from sprint4_budget import MAX_STEPS, lesson_reset, logs

from sensorai import lessons
from sensorai.agents import Lumberjack, RandomAgent, StickyRandomAgent
from sensorai.arrays import unpack_slots
from sensorai.bridge import Bridge
from sensorai.controls import nearest_turn, to_message
from sensorai.environment import Assignment, SensorAIVectorEnv
from sensorai.evaluation import EPISODES, evaluate, held_out_seeds
from sensorai.games import DEFAULT_HEAP_MB, Game, export_launch
from sensorai.observations import encode
from sensorai.rewards import describe
from sensorai.v0 import sensorai_pb2 as pb

BASELINES = Path(__file__).resolve().parents[1] / "baselines.json"
EVENTS_PORT = 5565
FIRST_PORT = 5571
LOG = "minecraft:oak_log"
CHOP_TICKS = 50  # a little less than a log takes by hand
FALL, DEADLY_FALL = 8, 40  # blocks


# ---- Events ----


class Recorder:
    """Steps a game and keeps the events of the current part of the test."""

    def __init__(self, bridge: Bridge):
        self.bridge = bridge
        self.lumberjack = Lumberjack(bridge.game)
        self.begin(bridge.reset().observation)

    def begin(self, seen: pb.Observation | None = None) -> None:
        self.seen = seen or self.seen
        self.events: list[pb.Event] = []
        self.logs_before = logs(self.bridge, self.seen)

    def step(self, action: pb.Action | None = None, times: int = 1) -> pb.StepReply:
        for _ in range(times):
            reply = self.bridge.step(action or pb.Action())
            self.events += reply.events
            self.seen = reply.observation
            if reply.dead:
                break
        return reply

    @property
    def gained(self) -> int:
        return logs(self.bridge, self.seen) - self.logs_before

    def collect(self, until: int) -> None:
        """Lets the lumberjack work until that many more logs are in the inventory."""
        for _ in range(MAX_STEPS):
            if self.gained >= until:
                break
            self.step(to_message(self.lumberjack.choose(encode(self.seen))))

    def ticks(self, name: str) -> list[int]:
        return [e.tick for e in self.events if describe(e) == name]

    def kinds(self) -> Counter:
        return Counter(e.WhichOneof("kind") for e in self.events)


def check_items(bridge: Bridge) -> dict[str, tuple[bool, str]]:
    """Chops a log, places it, mines it again, throws it away and picks it back up.

    Compares events with the inventory. The agent may chop a second log before it reaches the
    first one, but two breaks can't come faster than a log takes to chop by hand.
    """
    recorder = Recorder(bridge)
    results = {}

    def compare(name: str, broken: bool, placed: int = 0, used: int = 0) -> None:
        breaks = recorder.ticks(f"broken {LOG}")
        apart = min(np.diff(breaks), default=CHOP_TICKS)
        placements = len(recorder.ticks(f"placed {LOG}"))
        picked = sum(
            e.item_picked_up.count for e in recorder.events if describe(e) == f"picked_up {LOG}"
        )
        gained = recorder.gained + used
        ok = bool(breaks) == broken and apart >= CHOP_TICKS and placements == placed
        results[f"3 {name}"] = (
            ok and picked == gained and (picked > 0 or bool(placed)),
            f"broken at ticks {breaks}, {placements} placed, {picked} picked up; "
            f"the inventory gained {gained}",
        )

    recorder.begin(bridge.reset(lesson_reset(100)).observation)
    recorder.collect(1)
    compare("Chop", broken=True)

    items = unpack_slots(recorder.step().observation.inventory.slots).item_id
    slot = int(np.argmax(items == list(bridge.game.item_types).index(LOG)))
    recorder.step(pb.Action(hotbar=slot + 1))
    recorder.step(pb.Action(mouse_x=45), 4)  # away from the tree
    for _ in range(6):
        recorder.step(pb.Action(mouse_y=nearest_turn(45 - recorder.seen.body.pitch)))
    recorder.begin()
    recorder.step(pb.Action(use=True))
    compare("Place", broken=False, placed=1, used=1)

    recorder.begin()  # the block now stands under the crosshair
    recorder.collect(1)
    compare("Mine again", broken=True)

    recorder.step(pb.Action(mouse_y=45), 4)  # straight down, so it lands at our feet
    recorder.begin()
    recorder.step(pb.Action(drop=True))
    recorder.step(times=20)
    compare("Drop and pick up", broken=False, used=1)

    recorder.begin()
    recorder.step(pb.Action(inventory=True))
    recorder.step(times=3)
    recorder.step(pb.Action(inventory=True))
    seen = recorder.kinds()
    results["3 Screen"] = (seen == Counter(["screen_opened", "screen_closed"]), str(dict(seen)))
    return results


def check_fall(bridge: Bridge, deadly: bool) -> tuple[bool, str]:
    recorder = Recorder(bridge)
    before = recorder.seen.body.health
    reply = recorder.step(times=40)
    lost = before - reply.observation.body.health
    damage = sum(e.damage_taken.amount for e in recorder.events if e.HasField("damage_taken"))
    seen = recorder.kinds()
    del seen["screen_opened"]  # the death screen
    wanted = Counter(["damage_taken", "death"] if deadly else ["damage_taken"])
    # Food may heal a little afterwards, so compare with what the player lost at least.
    ok = seen == wanted and reply.dead == deadly and lost <= damage + 0.01 and damage > 0
    if deadly:
        ok = ok and abs(damage - before) < 0.01  # not more than the player had
    return ok, f"{dict(seen)}, {damage:g} damage, health down by {lost:g}"


def events() -> int:
    with ExitStack() as stack:
        games = [
            stack.enter_context(
                Game(f"budgetE{i}", EVENTS_PORT + i, {"testWorld": 12345, "testDrop": fall})
            )
            for i, fall in enumerate((FALL, DEADLY_FALL))
        ]
        progress("loading two worlds")
        for game in games:
            game.wait_for_log("joined the game")
        gentle, deadly = (stack.enter_context(g.connect()) for g in games)
        with ThreadPoolExecutor() as pool:
            died = pool.submit(check_fall, deadly, True)
            results = {"3 Damage": check_fall(gentle, False)} | check_items(gentle)
            results["3 Death"] = died.result()
    return report(results)


# ---- Baselines ----


def baselines(count: int, episodes: int, only: str | None) -> int:
    with ExitStack() as stack:
        games = [
            stack.enter_context(Game(f"budget{i}", FIRST_PORT + i, {"testWorld": 12345}))
            for i in range(count)
        ]
        progress(f"loading {count} worlds")
        for game in games:
            game.wait_for_log("joined the game")
        bridges = [stack.enter_context(g.connect()) for g in games]
        agents = {
            "random": RandomAgent(0),
            "sticky_random": StickyRandomAgent(0),
            "lumberjack": Lumberjack(bridges[0].game),
        }
        if only:
            agents = {only: agents[only]}
        scores = json.loads(BASELINES.read_text(encoding="utf-8")) if only else {}
        results = {}
        for lesson in lessons.stages():
            for name, agent in agents.items():
                started = time.perf_counter()
                score = evaluate(bridges, lesson, agent, held_out_seeds(episodes))
                scores.setdefault(lesson.name, {})[name] = asdict(score)
                detail = (
                    f"{score.success:.0%} of {score.episodes}, median {score.decisions} "
                    f"decisions, mean reward {score.reward:.2f}, {score.deaths} deaths"
                )
                results[f"5 {lesson.name} {name}"] = (score.episodes == EPISODES, detail)
                progress(f"{lesson.name} {name}: {detail} ({time.perf_counter() - started:.0f} s)")
    if episodes == EPISODES:
        BASELINES.write_text(json.dumps(scores, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report(results)


# ---- Long run ----


def soak(count: int, minutes: float) -> int:
    lesson = lessons.load("free_play")
    seeds = iter(range(10**9))
    python = psutil.Process()
    with ExitStack() as stack:
        games, bridges = start(stack, count, DEFAULT_HEAP_MB, None)
        env = SensorAIVectorEnv(bridges, lambda game: Assignment(lesson, next(seeds)))
        agent = StickyRandomAgent(0)
        observed, infos = env.reset()
        begun = np.ones(count, bool)
        speeds, memory, own, kinds, causes, bad = [], [], [], Counter(), Counter(), Counter()
        unlocks: Counter[str] = Counter()
        slowest = 0.0
        steps = episodes = 0
        for i in range(max(3, round(minutes * 60 / SAMPLE_SECONDS))):
            started, before = time.perf_counter(), steps
            while (elapsed := time.perf_counter() - started) < SAMPLE_SECONDS:
                round_started = time.perf_counter()
                actions = agent.act(observed, infos["action_mask"], begun)
                observed, rewards, terminated, truncated, infos = env.step(actions)
                begun = terminated | truncated
                steps += count
                for game in range(count):
                    info = infos["final_info"][game] if begun[game] else None
                    source = info or {k: infos[k][game] for k in ("events", "telemetry")}
                    seen = Counter(e.WhichOneof("kind") for e in source["events"])
                    kinds += seen
                    telemetry = source["telemetry"]
                    bad["drifted"] += telemetry.client_tick != telemetry.server_tick
                    bad["wrong death count"] += seen["death"] != terminated[game]
                    bad["not a number"] += not np.isfinite(rewards[game])
                    died = min(
                        (e.tick for e in source["events"] if e.HasField("death")), default=np.inf
                    )
                    for event in source["events"]:
                        if event.HasField("advancement_unlocked"):
                            unlocks["by dying" if event.tick >= died else "alive"] += 1
                            if event.tick >= died and rewards[game] > 0:
                                bad["paid for dying"] += 1
                    if info:
                        episodes += 1
                        causes[info["episode"]["death"] or "time"] += 1
                slowest = max(slowest, time.perf_counter() - round_started)
            speeds.append((steps - before) / elapsed)
            memory.append(max(memory_gb(games)))
            own.append(python.memory_info().rss / GB)
            if i % 10 == 0:
                progress(f"{speeds[-1]:.0f} decisions/s, {memory[-1]:.2f} GB, Python {own[-1]:.2f}")
    third = len(memory) // 3
    middle, last = max(memory[third : 2 * third]), max(memory[-third:])
    own_middle, own_last = max(own[third : 2 * third]), max(own[-third:])
    problems = {name: n for name, n in bad.items() if n}
    progress(f"events: {dict(kinds)}")
    progress(f"advancements unlocked: {dict(unlocks)}")
    progress(f"episodes ended by: {dict(causes)}")
    return report(
        {
            "4 Speed": (
                statistics.fmean(speeds) >= 100,
                f"{statistics.fmean(speeds):.0f} decisions/s from {count} games "
                f"(slowest half-minute {min(speeds):.0f})",
            ),
            "6 Memory": (
                max(memory) <= 4 and last <= middle * 1.1 and own_last <= own_middle * 1.1,
                f"{max(memory):.2f} GB in the largest game; peak {middle:.2f} GB in the middle "
                f"third, {last:.2f} GB in the last; "
                f"Python {own_middle:.2f}, then {own_last:.2f} GB",
            ),
            "6 Stability": (
                not problems,
                f"{minutes:g} minutes, {steps} steps, {episodes} episodes; "
                f"problems: {problems or 'none'}; slowest round {slowest:.1f} s",
            ),
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["events", "baselines", "soak"])
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--episodes", type=int, default=EPISODES)
    parser.add_argument("--only", help="score just this agent again, such as lumberjack")
    options = parser.parse_args()
    progress("building")
    export_launch()
    if options.mode == "events":
        sys.exit(events())
    if options.mode == "baselines":
        sys.exit(baselines(options.games, options.episodes, options.only))
    sys.exit(soak(options.games, options.minutes))
