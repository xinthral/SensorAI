"""Scores an agent on seeds that training never uses."""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import chain, count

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


def held_out_seeds(episodes: int = EPISODES) -> range:
    return range(HELD_OUT, HELD_OUT + episodes)


def evaluate(
    bridges: list[Bridge], lesson: Lesson, agent: Agent, seeds: Sequence[int] | None = None
) -> Score:
    """Plays every seed once. Interrupts whatever the games were doing; reset them afterwards."""
    wanted = list(held_out_seeds() if seeds is None else seeds)
    upcoming = chain(wanted, count(_SPARE))
    env = SensorAIVectorEnv(bridges, lambda game: Assignment(lesson, next(upcoming)))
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
    )
