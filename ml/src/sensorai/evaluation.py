"""Scores an agent on seeds that training never uses."""

import statistics
from collections import Counter, deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import batched, count

import numpy as np

from sensorai.agents import Agent
from sensorai.bridge import Bridge
from sensorai.environment import Assignment, SensorAIVectorEnv
from sensorai.lessons import Lesson

EPISODES = 100
HELD_OUT = 1_000_000  # training seeds stay below this
_SPARE = 2_000_000  # for games with nothing left to test; not counted


@dataclass(frozen=True)
class Score:
    lesson: str
    episodes: int
    success: float  # 0-1
    decisions: float | None  # median over the successes
    reward: float  # mean
    deaths: int
    fastest: int | None = None  # decisions, in the quickest success
    by_seed: dict[int, int | None] = field(default_factory=dict)  # decisions; None if it failed


def held_out_seeds(episodes: int = EPISODES) -> range:
    return range(HELD_OUT, HELD_OUT + episodes)


def evaluate(
    bridges: list[Bridge], lesson: Lesson, agent: Agent, seeds: Sequence[int] | None = None
) -> Score:
    """Plays every seed once. Interrupts whatever the games were doing; reset them afterwards."""
    wanted = list(held_out_seeds() if seeds is None else seeds)
    # In natural worlds, each game keeps to neighbouring seeds, which share a world.
    block = -(-len(wanted) // len(bridges)) if lesson.start else 1
    hand_out = _Seeds(wanted, len(bridges), block)
    env = SensorAIVectorEnv(bridges, lambda game: Assignment(lesson, hand_out(game)))
    episodes: dict[int, dict] = {}
    observed, infos = env.reset()
    started = np.ones(len(bridges), bool)
    while len(episodes) < len(wanted):
        actions = agent.act(observed, infos["action_mask"], started, env.seeds)
        observed, _, terminated, truncated, infos = env.step(actions)
        started = terminated | truncated
        for i in np.flatnonzero(started):
            episode = infos["final_info"][i]["episode"]
            if episode["seed"] < _SPARE:
                episodes[episode["seed"]] = episode
    results = list(episodes.values())
    wins = [e["decisions"] for e in results if e["success"]]
    return Score(
        lesson.name,
        len(results),
        len(wins) / len(results),
        statistics.median(wins) if wins else None,
        statistics.fmean(e["reward"] for e in results),
        sum(e["death"] is not None for e in results),
        min(wins, default=None),
        {seed: e["decisions"] if e["success"] else None for seed, e in sorted(episodes.items())},
    )


class _Seeds:
    """Hands out seeds to the games in blocks, then spare ones."""

    def __init__(self, seeds: Sequence[int], games: int, block: int):
        self._blocks = deque(map(deque, batched(seeds, block)))
        self._own: list[deque[int]] = [deque() for _ in range(games)]
        self._spare = count(_SPARE)

    def __call__(self, game: int) -> int:
        if not self._own[game] and self._blocks:
            self._own[game] = self._blocks.popleft()
        if self._own[game]:
            return self._own[game].popleft()
        return next(self._spare)


def race(scores: dict[str, Score]) -> dict[str, int]:
    """On how many seeds each agent succeeded in the fewest decisions.

    A shared first place counts for everyone in it, under "tied" as well. Seeds on which nobody
    succeeded count under "nobody".
    """
    wins = Counter({name: 0 for name in scores} | {"tied": 0, "nobody": 0})
    for seed in next(iter(scores.values())).by_seed:
        times = {name: s.by_seed[seed] for name, s in scores.items() if s.by_seed[seed] is not None}
        best = [name for name, time in times.items() if time == min(times.values())]
        wins.update(best or ["nobody"])
        wins["tied"] += len(best) > 1
    return dict(wins)
