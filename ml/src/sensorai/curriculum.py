"""Chooses each training episode's lesson and decides when to move on to the next one."""

from collections import deque

import numpy as np

from sensorai.environment import Assignment
from sensorai.evaluation import HELD_OUT, Score
from sensorai.lessons import Lesson, stages

# Share of episodes that repeat an earlier lesson, so it isn't forgotten.
REPLAY = 0.2
DECISIONS_BETWEEN_TESTS = 250_000
# Training episodes the success rate for fading hints is taken over.
RECENT = 100
FULL_HINTS_BELOW = 0.5


class Curriculum:
    """Pass `assign` to the environment, `record` each finished episode, and when `test_due`,
    evaluate `current` and hand the score to `tested`.
    """

    def __init__(
        self,
        random_scores: dict[str, float],
        lessons: tuple[Lesson, ...] | None = None,
        seed: int = 0,
        decisions_between_tests: int = DECISIONS_BETWEEN_TESTS,
    ):
        """`random_scores` holds the better random agent's success rate for each lesson."""
        self.lessons = lessons or stages()
        self.random_scores = random_scores
        self.decisions_between_tests = decisions_between_tests
        self.stage = 0
        self.finished = False
        self._tested_at = 0
        self._rng = np.random.default_rng(seed)
        self._recent = {x.name: deque(maxlen=RECENT) for x in self.lessons}
        for lesson in self.lessons:
            if lesson.gate_times_random and lesson.name not in random_scores:
                raise ValueError(f"{lesson.name} needs a random agent's score to compare with")

    @property
    def current(self) -> Lesson:
        return self.lessons[self.stage]

    def assign(self, game: int = 0) -> Assignment:
        lesson = self.current
        if self.stage and self._rng.random() < REPLAY:
            lesson = self.lessons[self._rng.integers(self.stage)]
        return Assignment(lesson, int(self._rng.integers(HELD_OUT)), self.hint_scale(lesson))

    def record(self, episode: dict) -> None:
        """Takes the `episode` entry of a finished episode's info."""
        self._recent[episode["lesson"]].append(bool(episode["success"]))

    def hint_scale(self, lesson: Lesson) -> float:
        """Full hints until half the episodes succeed, then fading to none at the gate."""
        rate = self.success_rate(lesson)
        if rate is None:
            return 1.0
        return float(np.clip((lesson.gate - rate) / (lesson.gate - FULL_HINTS_BELOW), 0, 1))

    def success_rate(self, lesson: Lesson) -> float | None:
        """Over the last training episodes; None until there are enough of them."""
        recent = self._recent[lesson.name]
        return sum(recent) / len(recent) if len(recent) == RECENT else None

    def test_due(self, decisions: int) -> bool:
        return not self.finished and decisions - self._tested_at >= self.decisions_between_tests

    def tested(self, score: Score, decisions: int) -> bool:
        """Moves on if the test was passed. Returns whether it was."""
        lesson = self.current
        if score.lesson != lesson.name:
            raise ValueError(f"expected a test of {lesson.name}, got {score.lesson}")
        self._tested_at = decisions
        needed = lesson.gate
        if lesson.gate_times_random:
            needed = max(needed, lesson.gate_times_random * self.random_scores[lesson.name])
        if score.success < needed:
            return False
        if self.stage + 1 < len(self.lessons):
            self.stage += 1
        else:
            self.finished = True
        return True

    def state_dict(self) -> dict:
        """Everything needed to resume; plain values, so it can be stored as JSON."""
        return {
            "stage": self.current.name,
            "finished": self.finished,
            "tested_at": self._tested_at,
            "recent": {name: list(results) for name, results in self._recent.items()},
            "rng": self._rng.bit_generator.state,
        }

    def load_state_dict(self, state: dict) -> None:
        self.stage = [x.name for x in self.lessons].index(state["stage"])
        self.finished = state["finished"]
        self._tested_at = state["tested_at"]
        for name, results in state["recent"].items():
            if name in self._recent:
                self._recent[name] = deque(results, maxlen=RECENT)
        self._rng.bit_generator.state = state["rng"]
