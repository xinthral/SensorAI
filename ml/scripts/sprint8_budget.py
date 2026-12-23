"""Sprint 8 budget test. Opens real games and closes them afterwards.

Usage:
  uv run python scripts/sprint8_budget.py craft [--episodes 100]  logs to a wooden pickaxe
  uv run python scripts/sprint8_budget.py run NAME --seed 1       one training run of C0 and C1

`craft` draws every tick and compares what the agent is told about a screen with the picture, also
while a player clicks at random. It then measures speed with the drawing off. Ask the owner before
`run`: it takes half an hour or more.
"""

import argparse
import itertools
import re
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

import numpy as np
from budget_common import progress, report

from sensorai import lessons
from sensorai.agents import Crafter, RandomAgent
from sensorai.controls import CURSOR_STEPS, to_message, uses_cursor
from sensorai.evaluation import evaluate, held_out_seeds
from sensorai.games import Game, export_launch
from sensorai.observations import SLOT_FACTS, encode
from sensorai.train import WORLD_SEED
from sensorai.v0 import sensorai_pb2 as pb

PORT = 5581
PICKAXE = "minecraft:wooden_pickaxe"
GATE = 0.95
SPEED_EPISODES = 40
RANDOM_EPISODES = 16
CHECKS = re.compile(
    r"Screen check: (\d+) pictures, (\d+) items, (\d+) without a screen, (\d+) wrong"
)
ON_SLOT = 0.5  # furthest from a slot's middle, in slots


def open_games(stack: ExitStack, count: int, **properties) -> tuple[list[Game], list]:
    games = [
        stack.enter_context(Game(f"craft{i}", PORT + i, {"testWorld": WORLD_SEED} | properties))
        for i in range(count)
    ]
    with ThreadPoolExecutor(count) as pool:
        list(pool.map(lambda game: game.wait_for_log("joined the game"), games))
    return games, [stack.enter_context(game.connect()) for game in games]


def craft(count: int, episodes: int) -> int:
    lesson = lessons.load("craft_pickaxe")
    results = {}
    with ExitStack() as stack:
        progress(f"opening {count} games that draw every tick")
        games, bridges = open_games(stack, count, watch="FAST", checkScreens=True)
        progress("crafting")
        score = evaluate(bridges, lesson, Crafter(bridges[0].game), held_out_seeds(episodes))
        progress("clicking at random")
        evaluate(bridges, lesson, RandomAgent(0), held_out_seeds(RANDOM_EPISODES))
        for bridge in bridges:
            bridge.reset(lesson.reset_request(0))  # writes the last totals
        time.sleep(1)
        checks = np.array([CHECKS.findall(game.log())[-1] for game in games], int).sum(0)
        problems = [x for game in games for x in re.findall(r"Screen check failed: .*", game.log())]
        failed = [seed for seed, decisions in score.by_seed.items() if decisions is None]
        layouts, events = one_episode(bridges[0], lesson)
        reach = slowest_reach(layouts)
    pictures, items, without, wrong = checks.tolist()
    results["1 Logs to a wooden pickaxe"] = (
        score.success >= GATE,
        f"{score.success:.0%} of {score.episodes}; median {score.decisions} decisions, "
        f"fastest {score.fastest}" + (f"; failed seeds {failed}" if failed else ""),
    )
    results["2 Only what a person sees"] = (
        wrong == 0 and pictures > 0 and without > 0,
        f"{pictures:,} pictures of screens with {items:,} items compared, and {without:,} moments "
        f"without a screen; {wrong} wrong" + "".join(f"\n      {x}" for x in problems[:5]),
    )
    results["- Events"] = check_events(events)
    results["- Reaching a slot (no limit)"] = (True, reach)
    with ExitStack() as stack:
        progress("speed, without drawing")
        _, bridges = open_games(stack, count)
        agent = Crafter(bridges[0].game)
        evaluate(bridges, lesson, agent, held_out_seeds(count))  # let Java finish optimizing first
        decisions, in_screen, seconds = timed(bridges, lesson, agent)
        results["- Speed (no limit)"] = (
            True,
            f"{decisions / seconds:.0f} decisions/s from {count} games, resets included; "
            f"a screen was open {in_screen / decisions:.0%} of the time",
        )
    return report(results)


def timed(bridges: list, lesson, agent: Crafter) -> tuple[int, int, float]:
    """Plays with the crafter and counts decisions, also those with a screen open."""
    counted = CountScreens(agent)
    started = time.perf_counter()
    evaluate(bridges, lesson, counted, held_out_seeds(SPEED_EPISODES))
    return counted.decisions, counted.in_screen, time.perf_counter() - started


class CountScreens:
    def __init__(self, agent: Crafter):
        self.agent = agent
        self.decisions = self.in_screen = 0

    def act(self, observations, masks, started, seeds=None) -> np.ndarray:
        self.decisions += len(started)
        self.in_screen += int((observations["screen"] > 0).sum())
        return self.agent.act(observations, masks, started, seeds)


def one_episode(bridge, lesson) -> tuple[dict[str, np.ndarray], list[pb.Event]]:
    """Where the slots of each screen are, and everything that happens on the way to a pickaxe."""
    crafter, started = Crafter(bridge.game), np.ones(1, bool)
    observation = bridge.reset(lesson.reset_request(1)).observation
    layouts, events = {}, []
    assert SLOT_FACTS[-2:] == ("x", "y")
    for _ in range(lesson.max_decisions):
        seen = encode(observation)
        if name := crafter.screens[seen["screen"][0]]:
            layouts[name] = seen["slot"][-2:, seen["slot"][0] > 0].T
        action = crafter.act({k: v[None] for k, v in seen.items()}, None, started)[0]
        started = np.zeros(1, bool)
        reply = bridge.step(to_message(action, uses_cursor(observation)))
        observation = reply.observation
        events += reply.events
        if any(e.item_crafted.item == PICKAXE for e in reply.events):
            return layouts, events
    raise RuntimeError("the crafter made no pickaxe")


def check_events(events: list[pb.Event]) -> tuple[bool, str]:
    """The reports about crafting and moving items, against what the crafter is known to do."""
    crafted = [
        (e.item_crafted.item, e.item_crafted.count) for e in events if e.HasField("item_crafted")
    ]
    moves = [e.item_moved for e in events if e.HasField("item_moved")]
    into_grid = [(m.item.removeprefix("minecraft:"), m.to_slot) for m in moves if 0 < m.to_slot < 9]
    wood, stick = "oak_planks", "stick"
    expected = [("oak_log", 1), (wood, 1), (wood, 3), *((wood, i) for i in (1, 2, 3, 4))]
    expected += [*((wood, i) for i in (1, 2, 3)), (stick, 5), (stick, 8)]
    taken = [m.item.removeprefix("minecraft:") for m in moves if m.from_slot == 0]
    screens = [e.screen_opened.screen for e in events if e.HasField("screen_opened")]
    made = Counter()
    for item, count in crafted:
        made[item.removeprefix("minecraft:")] += count
    ok = (
        into_grid == expected
        and set(taken) == {wood, stick, "crafting_table", "wooden_pickaxe"}
        and made == {wood: 16, stick: 4, "crafting_table": 1, "wooden_pickaxe": 1}
        and screens == [Crafter.INVENTORY, Crafter.CRAFTING]
    )
    return ok, f"crafted {dict(made)}; {len(into_grid)} moves into the grid; opened {screens}" + (
        "" if ok else f"; grid {into_grid}, taken {taken}"
    )


def slowest_reach(layouts: dict[str, np.ndarray]) -> str:
    """Decisions needed from every slot, and from the middle, to every other slot."""
    needed, lines = steps_needed(), []
    for name, slots in layouts.items():
        starts = np.vstack([[0, 0], slots])
        ways = [b - a for a, b in itertools.product(starts, slots)]
        times = [max(needed(x), needed(y)) for x, y in ways]
        lines.append(
            f"{name} ({len(slots)} slots): median {statistics.median(times)}, most {max(times)}"
        )
    return "; ".join(lines) + " decisions, from the middle or any slot"


def steps_needed():
    """How many cursor steps along one axis bring it within a slot's edges."""
    reached = [{0}]
    for _ in range(4):  # in ninths of a slot
        reached.append({a + round(9 * b) for a in reached[-1] for b in CURSOR_STEPS})

    def needed(distance: float) -> int:
        for steps, places in enumerate(reached):
            if any(abs(place / 9 - distance) < ON_SLOT for place in places):
                return steps
        return len(reached)

    return needed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["craft", "run"])
    parser.add_argument("name", nargs="?", help="the training run's folder in ml/runs")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--episodes", type=int, default=100)
    options = parser.parse_args()
    if options.mode == "run" and not options.name:
        parser.error("name the run")
    progress("building")
    export_launch()
    if options.mode == "run":
        from sprint7_budget import run  # the same run, with the changed senses

        return run(options.name, options.seed, options.games)
    return craft(options.games, options.episodes)


if __name__ == "__main__":
    sys.exit(main())
