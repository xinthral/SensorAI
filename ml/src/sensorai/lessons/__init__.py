"""Lessons: where an episode happens, when it succeeds and what is rewarded. One TOML file each."""

import tomllib
from dataclasses import dataclass, field, fields
from functools import cache
from pathlib import Path

from sensorai.controls import GROUPS
from sensorai.v0 import sensorai_pb2 as pb

FOLDER = Path(__file__).parent
LIVES_PER_WORLD = 20
FIRST_KINDS = ("broken", "placed", "picked_up", "crafted", "smelted", "eaten", "killed")


@dataclass(frozen=True)
class Area:
    size: int
    trees: int


@dataclass(frozen=True)
class Start:
    """A life in a natural world. A new world is made for every `LIVES_PER_WORLD` seeds."""

    spread: int
    tree_within: int = 0


@dataclass(frozen=True)
class Success:
    """Any one of these ends the episode as a success. None set means it can't succeed."""

    crosshair_on_target: bool = False
    picked_up: tuple[str, ...] = ()
    crafted: tuple[str, ...] = ()


@dataclass(frozen=True)
class Hints:
    approach: float = 0.0
    aim: float = 0.0
    mining: float = 0.0


@dataclass(frozen=True)
class Rewards:
    death: float
    health_lost: float
    time: float
    success: float = 0.0
    advancement: float = 0.0
    first: dict[str, float] = field(default_factory=dict)
    hints: Hints = Hints()


@dataclass(frozen=True)
class Lesson:
    name: str
    title: str
    max_decisions: int
    rewards: Rewards
    stage: int | None = None
    gate: float | None = None
    gate_times_random: float | None = None
    max_idle_decisions: int | None = None
    target_blocks: tuple[str, ...] = ()
    disabled: tuple[str, ...] = ()
    area: Area | None = None
    start: Start | None = None
    items: dict[str, int] = field(default_factory=dict)  # to begin with, in random slots
    task: int | None = None
    success: Success = Success()

    @property
    def task_id(self) -> int:
        """What the agent is told. 0 means no particular lesson."""
        if self.task is not None:
            return self.task
        return 0 if self.stage is None else self.stage + 1

    def world_of(self, seed: int) -> int | None:
        """The seed of the natural world this life belongs in; None if any open world will do."""
        return seed // LIVES_PER_WORLD if self.start else None

    def reset_request(self, seed: int) -> pb.ResetRequest:
        request = pb.ResetRequest(kind=pb.ResetRequest.KIND_SOFT, seed=seed, task_id=self.task_id)
        if self.area:
            request.area.size = self.area.size
            request.area.trees = self.area.trees
        if self.start:
            request.start.spread = self.start.spread
            request.start.tree_within = self.start.tree_within
        for item, count in self.items.items():
            request.items.add(item=item, count=count)
        return request


def parse(name: str, text: str) -> Lesson:
    data = tomllib.loads(text)
    rewards = dict(data.pop("rewards"))
    hints = _build(Hints, rewards.pop("hints", {}), name)
    parts = {
        "rewards": _build(Rewards, rewards | {"hints": hints}, name),
        "success": _build(Success, data.pop("success", {}), name),
    }
    if "area" in data:
        parts["area"] = _build(Area, data.pop("area"), name)
    if "start" in data:
        parts["start"] = _build(Start, data.pop("start"), name)
    lesson = _build(Lesson, data | parts | {"name": name}, name)
    _check(lesson)
    return lesson


def load(name: str) -> Lesson:
    return parse(name, (FOLDER / f"{name}.toml").read_text(encoding="utf-8"))


@cache
def stages() -> tuple[Lesson, ...]:
    """Every curriculum lesson, in order."""
    lessons = [load(path.stem) for path in FOLDER.glob("*.toml")]
    ordered = sorted((x for x in lessons if x.stage is not None), key=lambda x: x.stage)
    if [x.stage for x in ordered] != list(range(len(ordered))):
        raise ValueError(f"stages must count up from 0: {[(x.name, x.stage) for x in ordered]}")
    return tuple(ordered)


def _build(kind: type, values: dict, lesson: str):
    unknown = set(values) - {f.name for f in fields(kind)}
    if unknown:
        raise ValueError(f"{lesson}: unknown setting {', '.join(sorted(unknown))}")
    return kind(**{k: tuple(v) if isinstance(v, list) else v for k, v in values.items()})


def _check(lesson: Lesson) -> None:
    """Refuses settings that would make a known exploit pay."""
    r = lesson.rewards
    problems = []
    if max(r.death, r.health_lost, r.time) > 0:
        problems.append("death, health_lost and time must not be positive")
    if r.time * lesson.max_decisions < r.death / 2:
        problems.append("the time cost adds up to more than half the death penalty")
    if min(r.hints.approach, r.hints.aim, r.hints.mining) < 0:
        problems.append("hints must not be negative")
    if lesson.area and lesson.start:
        problems.append("a lesson has an area or a natural start, not both")
    if lesson.stage is not None and lesson.gate is None:
        problems.append("a stage needs a gate")
    if any(not 1 <= count <= 64 for count in lesson.items.values()):
        problems.append("a lesson can start with 1 to 64 of an item")
    for name in lesson.disabled:
        if name not in GROUPS:
            problems.append(f"no control is called {name!r}")
    for key in r.first:
        if key.split(" ")[0] not in FIRST_KINDS or len(key.split(" ")) != 2:
            problems.append(f"{key!r} is not '<{'|'.join(FIRST_KINDS)}> <id>'")
    if problems:
        raise ValueError(f"{lesson.name}: " + "; ".join(problems))
