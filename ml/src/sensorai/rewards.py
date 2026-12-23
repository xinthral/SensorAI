"""Turns what happened in a step into a reward, split by reason.

Hints use a progress score from 0 to 1. Approaching and aiming pay for the change in that score,
so walking to a tree and back again earns nothing overall. Mining pays only for getting further
than ever before in this life, and keeps it: a beginner always stops too early, and would learn
nothing if that took the reward back. Everything called "first" pays once per life.
"""

from sensorai.lessons import Lesson
from sensorai.v0 import sensorai_pb2 as pb

# Beyond this many blocks, getting closer earns nothing.
APPROACH_RANGE = 24.0
DEFAULT_DISCOUNT = 0.99
# How deep advancements add to their value: 1 + depth / 10.
DEPTH_BONUS = 0.1

_ITEM_EVENTS = {
    "item_picked_up": "picked_up",
    "item_crafted": "crafted",
    "item_smelted": "smelted",
    "food_eaten": "eaten",
}
_BLOCK_EVENTS = {"block_broken": "broken", "block_placed": "placed"}


class RewardEngine:
    """Scores one episode at a time. `reset` starts the next one."""

    def __init__(self, lesson: Lesson, vision_types: list[str], discount: float = DEFAULT_DISCOUNT):
        """`discount` must match the trainer's, or hints could change what the best behaviour is."""
        self.lesson = lesson
        self.discount = discount
        self.targets = {vision_types.index(name) for name in lesson.target_blocks}
        self._earned: set[str] = set()
        self._progress: dict[str, float] = {}
        self._mined = 0.0  # the furthest this life
        self._hint_scale = 1.0

    def reset(self, reply: pb.ResetReply, hint_scale: float = 1.0) -> None:
        self._earned = set()
        self._hint_scale = hint_scale
        self._progress = self._measure(reply.telemetry)
        self._mined = self._mining(reply.observation)

    def step(self, reply: pb.StepReply, success: bool = False) -> dict[str, float]:
        """Reward by reason. Their sum is the step's reward."""
        rewards = self.lesson.rewards
        parts = {"time": rewards.time}
        if success:
            parts["success"] = rewards.success
        if reply.dead:
            parts["death"] = rewards.death
        self._score_events(reply.events, parts)
        self._score_hints(reply, over=success or reply.dead, parts=parts)
        return parts

    def _score_events(self, events: list[pb.Event], parts: dict[str, float]) -> None:
        rewards = self.lesson.rewards
        # Dying must never pay: some advancements unlock through the hit that kills.
        died = min((e.tick for e in events if e.HasField("death")), default=None)
        for event in events:
            kind = event.WhichOneof("kind")
            if kind == "damage_taken":
                lost = rewards.health_lost * event.damage_taken.amount
                parts["health"] = parts.get("health", 0) + lost
                continue
            if died is not None and event.tick >= died:
                continue
            if kind == "advancement_unlocked" and rewards.advancement:
                unlocked = event.advancement_unlocked
                value = rewards.advancement * (1 + DEPTH_BONUS * unlocked.depth)
                self._pay_once(f"advancement {unlocked.advancement}", value, "advancement", parts)
            name = describe(event)
            if name in rewards.first:
                self._pay_once(name, rewards.first[name], "first", parts)

    def _pay_once(self, name: str, value: float, reason: str, parts: dict[str, float]) -> None:
        if name not in self._earned:
            self._earned.add(name)
            parts[reason] = parts.get(reason, 0) + value

    def _score_hints(self, reply: pb.StepReply, over: bool, parts: dict[str, float]) -> None:
        now = self._measure(reply.telemetry)
        for name, before in self._progress.items():
            worth = getattr(self.lesson.rewards.hints, name) * self._hint_scale
            if worth:
                after = 0.0 if over else self.discount * now[name]
                parts[name] = worth * (after - before)
        self._progress = now
        worth = self.lesson.rewards.hints.mining * self._hint_scale
        further = max(0.0, self._mining(reply.observation) - self._mined)
        self._mined += further
        if worth:
            parts["mining"] = worth * further

    def _mining(self, seen: pb.Observation) -> float:
        crosshair = seen.crosshair
        return crosshair.break_progress if crosshair.type_id in self.targets else 0.0

    def _measure(self, telemetry: pb.Telemetry) -> dict[str, float]:
        """How far along each hint is, from 0 to 1."""
        approach = aim = 0.0
        if telemetry.HasField("target_distance"):
            approach = 1 - min(telemetry.target_distance, APPROACH_RANGE) / APPROACH_RANGE
            aim = 1 - telemetry.target_angle / 180
        return {"approach": approach, "aim": aim}


def describe(event: pb.Event) -> str:
    """For example "broken minecraft:oak_log", as used in lesson files; "" for other events."""
    kind = event.WhichOneof("kind")
    if kind in _BLOCK_EVENTS:
        return f"{_BLOCK_EVENTS[kind]} {getattr(event, kind).block}"
    if kind in _ITEM_EVENTS:
        return f"{_ITEM_EVENTS[kind]} {getattr(event, kind).item}"
    if kind == "entity_killed":
        return f"killed {event.entity_killed.entity}"
    return ""
