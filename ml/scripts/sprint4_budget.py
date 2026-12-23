"""Sprint 4 budget test. Opens real games and closes them afterwards.

Usage:
  uv run python scripts/sprint4_budget.py lesson              resets and the scripted lumberjack
  uv run python scripts/sprint4_budget.py speed [--minutes 5] four games with sensing on

Hidden blocks are checked by the game test (launch-test.ps1).
"""

import argparse
import statistics
import sys
import time
from contextlib import ExitStack

import numpy as np
from budget_common import progress, report
from sprint3_budget import Players, start

from sensorai.agents import Lumberjack
from sensorai.arrays import unpack_slots, unpack_vision
from sensorai.bridge import Bridge, BridgeError
from sensorai.controls import nearest_turn, to_message
from sensorai.games import DEFAULT_HEAP_MB, Game, export_launch
from sensorai.observations import encode
from sensorai.v0 import sensorai_pb2 as pb

RESETS = 60
TREES_TO_CHOP = 20
LESSON_PORT = 5563
MAX_STEPS = 400


def lesson_reset(seed: int) -> pb.ResetRequest:
    area = pb.LessonArea(size=24, trees=6)
    return pb.ResetRequest(kind=pb.ResetRequest.KIND_SOFT, seed=seed, task_id=1, area=area)


def logs(bridge: Bridge, observation: pb.Observation) -> int:
    slots = unpack_slots(observation.inventory.slots)
    log = list(bridge.game.item_types).index(Lumberjack.LOG)
    return int(slots.count[slots.item_id == log].sum())


def chop_and_collect(bridge: Bridge, seed: int) -> int | None:
    """Steps until a log is in the inventory, or None if it takes too long."""
    lumberjack = Lumberjack(bridge.game)
    observation = bridge.reset(lesson_reset(seed)).observation
    for step in range(MAX_STEPS):
        if logs(bridge, observation):
            return step
        reply = bridge.step(to_message(lumberjack.choose(encode(observation))))
        if reply.dead:
            return None
        observation = reply.observation
    return None


def unclean(reply: pb.ResetReply) -> list[str]:
    """What a new episode still carries over from the last one."""
    seen = reply.observation
    problems = {
        "health": seen.body.health != 20,
        "hunger": seen.body.hunger != 20,
        "effects": len(seen.body.effects) > 0,
        "items": bool(unpack_slots(seen.inventory.slots).item_id.any()),
        "advancements": len(seen.context.unlocked_advancements) > 0,
        "screen": seen.gui.screen_type != 0,
        "blind": not unpack_vision(seen.vision).type_id.any(),
    }
    return [name for name, bad in problems.items() if bad]


def same_view(first: pb.Observation, second: pb.Observation) -> bool:
    return first.vision == second.vision


def check_resets(bridge: Bridge) -> tuple[bool, str]:
    bridge.reset(lesson_reset(0))
    seconds, dirty, changed, before = [], [], 0, None
    for i in range(RESETS):
        # Dig, place nothing, wander: something for the next reset to undo.
        for _ in range(10):
            bridge.step(pb.Action(move=1, attack=True, mouse_y=20))
        started = time.perf_counter()
        reply = bridge.reset(lesson_reset(i // 2))
        seconds.append(time.perf_counter() - started)
        dirty += unclean(reply)
        if i % 2:
            changed += not same_view(reply.observation, before)  # same seed twice
        before = reply.observation
    median = statistics.median(seconds)
    return (
        median <= 1 and not dirty and not changed,
        f"median {median * 1000:.0f} ms, slowest {max(seconds) * 1000:.0f} ms over {RESETS}; "
        f"left over: {sorted(set(dirty)) or 'nothing'}; "
        f"{changed} of {RESETS // 2} repeated seeds looked different",
    )


def check_controls(bridge: Bridge) -> tuple[bool, str]:
    steps = []
    for seed in range(TREES_TO_CHOP):
        steps.append(chop_and_collect(bridge, 100 + seed))
    done = [s for s in steps if s is not None]
    detail = f"{len(done)} of {TREES_TO_CHOP} lessons ended with a log in the inventory"
    if done:
        detail += f", after {statistics.median(done):.0f} steps (median)"
    failed = [100 + i for i, s in enumerate(steps) if s is None]
    return len(done) >= 0.8 * TREES_TO_CHOP, detail + (f"; failed seeds {failed}" if failed else "")


def check_single_presses(bridge: Bridge) -> tuple[bool, str]:
    """Hotbar, inventory key and drop each do one thing per step."""
    bridge.reset(lesson_reset(1))
    slot = bridge.step(pb.Action(hotbar=4)).observation.inventory.selected_hotbar
    opened = bridge.step(pb.Action(inventory=True)).observation.gui.screen_type
    still = bridge.step(pb.Action(move=1, mouse_x=45)).observation
    closed = bridge.step(pb.Action(inventory=True)).observation.gui.screen_type
    ok = slot == 3 and bridge.game.screen_types[opened] == "minecraft:inventory" and closed == 0
    ok = ok and still.gui.screen_type == opened and abs(still.body.velocity_forward) < 0.01
    return ok, (
        f"hotbar slot {slot + 1} of 4 wanted; inventory key opened "
        f"screen {opened}, then left {closed}; "
        f"speed while open {still.body.velocity_forward:.2f}"
    )


def check_use_and_drop(bridge: Bridge) -> tuple[bool, str]:
    """Places the log a lumberjack collected, gets another, and drops that."""
    log = list(bridge.game.item_types).index(Lumberjack.LOG)
    changes = []
    for action in (pb.Action(use=True), pb.Action(drop=True)):
        if chop_and_collect(bridge, 100) is None:
            return False, "no log to try it with"
        items = unpack_slots(bridge.step(pb.Action()).observation.inventory.slots).item_id
        slot = int(np.argmax(items == log))  # saplings may come first
        before = bridge.step(pb.Action(hotbar=slot + 1)).observation
        for _ in range(4):
            before = bridge.step(pb.Action(mouse_x=45)).observation  # away from the tree
        for _ in range(6):
            # At the ground just ahead; the game won't place a block where the player stands.
            turn = nearest_turn(45 - before.body.pitch)
            before = bridge.step(pb.Action(mouse_y=turn)).observation
        after = bridge.step(action).observation
        changes.append(logs(bridge, after) - logs(bridge, before))
    return changes == [
        -1,
        -1,
    ], f"logs after placing one: {changes[0]:+}, after dropping one: {changes[1]:+}"


def check_refusals(bridge: Bridge) -> tuple[bool, str]:
    refused = 0
    for request in (
        pb.ResetRequest(kind=pb.ResetRequest.KIND_HARD, area=pb.LessonArea(size=24, trees=6)),
        pb.ResetRequest(area=pb.LessonArea(size=1000, trees=1)),
    ):
        try:
            bridge.reset(request)
        except BridgeError:
            refused += 1
    return refused == 2, f"{refused} of 2 impossible resets refused"


def lesson() -> int:
    results = {}
    with Game("budgetL", LESSON_PORT, {"testWorld": 12345}) as game:
        progress("loading the lesson world")
        with game.connect() as bridge:
            progress("resets")
            results["2 Soft reset"] = check_resets(bridge)
            progress("chopping trees")
            results["5 Controls"] = check_controls(bridge)
            results["- Single presses"] = check_single_presses(bridge)
            results["- Use and drop"] = check_use_and_drop(bridge)
            results["- Refusals"] = check_refusals(bridge)
    return report(results)


class CheckedPlayers(Players):
    """Also times sensing and checks what follows each death."""

    def __init__(self, bridges: list[Bridge], seed: int):
        super().__init__(bridges, seed)
        self.sense_ms: list[float] = []
        self.dirty: set[str] = set()
        self.refused = 0
        self.kinds: set[int] = set()

    def on_reply(self, reply: pb.StepReply) -> None:
        self.sense_ms.append(reply.sense_nanos / 1e6)
        if self.steps % 50 == 0:
            self.kinds |= set(np.unique(unpack_vision(reply.observation.vision).type_id).tolist())

    def on_death(self, bridge: Bridge) -> None:
        try:
            bridge.step(pb.Action())
        except BridgeError:
            self.refused += 1  # a dead player can't act

    def on_reset(self, reply: pb.ResetReply) -> None:
        self.dirty |= set(unclean(reply))


def speed(count: int, minutes: float) -> int:
    with ExitStack() as stack:
        _, bridges = start(stack, count, DEFAULT_HEAP_MB, None)
        CheckedPlayers(bridges, 0).run(20)  # let Java finish optimizing first
        progress(f"measuring for {minutes:g} minutes")
        players = CheckedPlayers(bridges, 1)
        overall = players.run(minutes * 60)
        names = bridges[0].game.vision_types
        progress("seen: " + ", ".join(names[k] for k in sorted(players.kinds)))
    sense = statistics.median(players.sense_ms)
    p99 = statistics.quantiles(players.sense_ms, n=100)[98]
    return report(
        {
            "1 Sensing time": (sense <= 5, f"median {sense:.2f} ms, p99 {p99:.2f} ms per step"),
            "3 Speed": (overall >= 100, f"{overall:.0f} decisions/s from {count} games"),
            "6 Death": (
                players.deaths > 0
                and players.refused == players.deaths
                and not players.dirty
                and players.drift == 0,
                f"{players.deaths} deaths, each followed by a new episode; "
                f"left over: {sorted(players.dirty) or 'nothing'}; "
                f"{players.drift} of {players.steps} steps drifted",
            ),
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["lesson", "speed"])
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--minutes", type=float, default=5)
    options = parser.parse_args()
    progress("building")
    export_launch()
    sys.exit(lesson() if options.mode == "lesson" else speed(options.games, options.minutes))
