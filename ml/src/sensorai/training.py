"""Runs training: play, learn, test, log and save, until told to stop.

Each run has a folder with `config.json`, TensorBoard logs and `checkpoints/`:
the last few, the best one, and one per separate test.
"""

import json
import os
import subprocess
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch
from torch.utils.tensorboard import SummaryWriter

from sensorai.bridge import Bridge
from sensorai.curriculum import DECISIONS_BETWEEN_TESTS, Curriculum
from sensorai.environment import SensorAIVectorEnv
from sensorai.evaluation import EPISODES, Score, evaluate, held_out_seeds
from sensorai.network import ActorCritic, TableSizes, build
from sensorai.ppo import Learner, Settings, choose
from sensorai.v0 import sensorai_pb2 as pb

ML = Path(__file__).resolve().parents[2]
RUNS = ML / "runs"
BASELINES = ML / "baselines.json"
KEEP = 5


@dataclass(frozen=True)
class Config:
    seed: int = 0
    decisions_between_tests: int = DECISIONS_BETWEEN_TESTS
    test_episodes: int = EPISODES
    minutes_between_checkpoints: float = 10.0
    ppo: Settings = field(default_factory=Settings)

    @classmethod
    def from_dict(cls, values: dict) -> "Config":
        return cls(**values | {"ppo": Settings(**values["ppo"])})


class PolicyAgent:
    """Plays with a trained network, for tests and for watching.

    Choices are random as in training, but every episode's randomness comes from its own seed.
    """

    def __init__(self, network: ActorCritic):
        self.network = network
        self._memory = None

    @torch.no_grad()
    def act(self, observations, masks, started, seeds) -> np.ndarray:
        if self._memory is None or started.all():
            self._memory = self.network.begin(len(started))
            self._rngs = [None] * len(started)
        for i in np.flatnonzero(started):
            self._rngs[i] = np.random.default_rng(int(seeds[i]))
        device = self.network.places.device
        log_probs, _, self._memory = self.network(
            {k: torch.as_tensor(v)[None].to(device) for k, v in observations.items()},
            torch.as_tensor(masks)[None].to(device),
            torch.as_tensor(started)[None].to(device),
            self._memory,
        )
        log_probs = log_probs[0].cpu()
        noise = np.stack([rng.random(log_probs.shape[1:]) for rng in self._rngs])
        return choose(log_probs, torch.as_tensor(noise)).numpy()


class Trainer:
    def __init__(
        self,
        bridges: list[Bridge],
        folder: Path,
        config: Config | None = None,
        random_scores: dict[str, float] | None = None,
        device: str | None = None,
    ):
        """Continues the run in `folder` if there is one, with its own config."""
        self.folder = folder
        saved = folder / "config.json"
        if saved.exists():
            old = json.loads(saved.read_text(encoding="utf-8"))["config"]
            if config is not None and asdict(config) != old:
                raise ValueError(f"{folder.name} already exists with other settings")
            config = Config.from_dict(old)
        self.config = config or Config()
        self.bridges = bridges
        game = bridges[0].game
        self.tables = _tables(game)
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        torch.manual_seed(self.config.seed)
        network = build(TableSizes.of(game)).to(self.device)
        self.learner = Learner(network, self.config.ppo, self.config.seed, self._finished)
        self.curriculum = Curriculum(
            random_scores if random_scores is not None else load_random_scores(),
            seed=self.config.seed,
            decisions_between_tests=self.config.decisions_between_tests,
        )
        self.decisions = 0
        self.best = (-1, -1.0)  # lessons passed, success in the next one
        self.hours = 0.0  # spent training, tests included
        # When each lesson first succeeded: decisions and hours of training.
        self.firsts: dict[str, dict[str, float]] = {}
        self.scores: list[tuple[int, Score]] = []
        self._episodes: deque[dict] = deque(maxlen=100)
        self._new: list[dict] = []
        self._saved_at = time.monotonic()
        folder.mkdir(parents=True, exist_ok=True)
        latest = self.latest()
        if latest:
            self._load(latest)
        elif not saved.exists():
            saved.write_text(json.dumps(self._describe(game), indent=2) + "\n", encoding="utf-8")
        self.log = SummaryWriter(folder, purge_step=self.decisions if latest else None)
        self.env = SensorAIVectorEnv(bridges, self.curriculum.assign, self.config.ppo.discount)
        self.learner.play_in(self.env)

    def run(self, decisions: int | None = None, seconds: float | None = None) -> None:
        """Trains until every lesson is passed or a limit is reached, then saves."""
        started = time.monotonic()
        try:
            while not self.curriculum.finished:
                if decisions is not None and self.decisions >= decisions:
                    break
                if seconds is not None and time.monotonic() - started >= seconds:
                    break
                self.step()
        except KeyboardInterrupt:
            print("stopping", flush=True)
        self.save()
        self.log.flush()

    def step(self) -> dict[str, float]:
        """Plays a while, learns from it, and tests and saves when it's time."""
        began = time.perf_counter()
        batch = self.learner.collect()
        played = time.perf_counter()
        report = self.learner.update(batch)
        learned = time.perf_counter()
        count = batch.rewards.numel()
        self.decisions += count
        self.hours += (learned - began) / 3600
        report["decisions_per_second"] = count / (learned - began)
        report["share_of_time_learning"] = (learned - played) / (learned - began)
        self._write(report)
        self._note_firsts()
        if self.curriculum.test_due(self.decisions):
            self.test()
        if time.monotonic() - self._saved_at >= 60 * self.config.minutes_between_checkpoints:
            self.save()
        return report

    def test(self) -> Score:
        """The separate test that decides whether to move on."""
        began = time.perf_counter()
        lesson, stage = self.curriculum.current, self.curriculum.stage
        seeds = held_out_seeds(self.config.test_episodes)
        score = evaluate(self.bridges, lesson, PolicyAgent(self.learner.network), seeds)
        self.hours += (time.perf_counter() - began) / 3600
        passed = self.curriculum.tested(score, self.decisions)
        self.scores.append((self.decisions, score))
        self.log.add_scalar(f"test/{lesson.name}", score.success, self.decisions)
        print(
            f"test after {self.decisions:,}: {lesson.name} {score.success:.0%}"
            f"{', passed' if passed else ''}",
            flush=True,
        )
        self.save(f"test_{self.decisions}")
        # Failing the next lesson completely is no better than having just reached it.
        reached = (stage + 1, 0.0) if passed else (stage, score.success)
        if reached > self.best:
            self.best = reached
            self.save("best")
        self.learner.play_in(self.env)  # the test interrupted the training episodes
        return score

    def save(self, name: str | None = None) -> Path:
        """Without a name: one of the regular checkpoints, of which only the last few stay."""
        folder = self.folder / "checkpoints"
        folder.mkdir(exist_ok=True)
        path = folder / f"{name or f'step_{self.decisions:012}'}.pt"
        state = {
            "decisions": self.decisions,
            "learner": self.learner.state_dict(),
            "curriculum": self.curriculum.state_dict(),
            "best": self.best,
            "hours": self.hours,
            "firsts": self.firsts,
            "tables": self.tables,
        }
        partial = path.with_suffix(".partial")
        torch.save(state, partial)
        os.replace(partial, path)  # so a crash can't leave half a file
        if name is None:
            self._saved_at = time.monotonic()
            for old in sorted(folder.glob("step_*.pt"))[:-KEEP]:
                old.unlink()
        return path

    def latest(self) -> Path | None:
        return max((self.folder / "checkpoints").glob("step_*.pt"), default=None)

    def _load(self, path: Path) -> None:
        state = read_checkpoint(path, self.tables, self.device)
        self.learner.load_state_dict(state["learner"])
        self.curriculum.load_state_dict(state["curriculum"])
        self.decisions = state["decisions"]
        self.best = tuple(state["best"])
        self.hours = state["hours"]
        self.firsts = state["firsts"]
        print(f"continuing after {self.decisions:,} decisions", flush=True)

    def _note_firsts(self) -> None:
        for episode in self._new:
            lesson = episode["lesson"]
            if episode["success"] and lesson not in self.firsts:
                self.firsts[lesson] = {"decisions": self.decisions, "hours": self.hours}
                print(
                    f"first success in {lesson} after {self.decisions:,} decisions, "
                    f"{self.hours:.2f} hours",
                    flush=True,
                )
        self._new = []

    def success_rate(self) -> float | None:
        """Over the last 100 training episodes of the current lesson; None before that many."""
        return self.curriculum.success_rate(self.curriculum.current)

    def _finished(self, info: dict) -> None:
        episode = info["episode"]
        self.curriculum.record(episode)
        self._episodes.append(episode)
        self._new.append(episode)

    def _write(self, report: dict[str, float]) -> None:
        def add(name: str, value: float) -> None:
            self.log.add_scalar(name, value, self.decisions)

        for name, value in report.items():
            add(f"health/{name}", value)
        add("curriculum/stage", self.curriculum.stage)
        add("curriculum/hints", self.curriculum.hint_scale(self.curriculum.current))
        for name in {e["lesson"] for e in self._new}:
            recent = [e for e in self._episodes if e["lesson"] == name]
            add(f"{name}/success", np.mean([e["success"] for e in recent]))
            add(f"{name}/reward", np.mean([e["reward"] for e in recent]))
            add(f"{name}/decisions", np.mean([e["decisions"] for e in recent]))
            add(f"{name}/deaths", np.mean([e["death"] is not None for e in recent]))
            parts: Counter[str] = Counter()
            for episode in recent:
                parts.update(episode["reward_parts"])
            for part, total in parts.items():
                add(f"{name}/reward_{part}", total / len(recent))
        with (self.folder / "episodes.jsonl").open("a", encoding="utf-8") as file:
            for episode in self._new:
                so_far = {"decisions_so_far": self.decisions, "hours_so_far": round(self.hours, 4)}
                file.write(json.dumps(so_far | episode) + "\n")

    def _describe(self, game: pb.HelloReply) -> dict:
        return {
            "config": asdict(self.config),
            "commit": _commit(),
            "schema_version": game.schema_version,
            "mod_version": game.mod_version,
            "minecraft_version": game.minecraft_version,
            "games": len(self.bridges),
            "parameters": self.learner.network.parameter_count(),
        }


def read_checkpoint(path: Path, tables: dict[str, list[str]], device: str) -> dict:
    """Refuses a checkpoint from a game with other blocks or items: their numbers would differ."""
    state = torch.load(path, map_location=device, weights_only=True)
    for name, entries in state["tables"].items():
        if entries != tables[name]:
            raise ValueError(f"{path.name} was trained with other {name.replace('_', ' ')}")
    return state


def load_agent(path: Path, game: pb.HelloReply, device: str) -> tuple[PolicyAgent, dict]:
    """The agent saved in a checkpoint, and the rest of that checkpoint."""
    state = read_checkpoint(path, _tables(game), device)
    network = build(TableSizes.of(game)).to(device)
    network.load_state_dict(state["learner"]["network"])
    return PolicyAgent(network), state


def load_random_scores() -> dict[str, float]:
    """The better random agent's success rate for each lesson."""
    scores = json.loads(BASELINES.read_text(encoding="utf-8"))
    return {
        lesson: max(agents[name]["success"] for name in ("random", "sticky_random"))
        for lesson, agents in scores.items()
    }


def _tables(game: pb.HelloReply) -> dict[str, list[str]]:
    names = ("vision_types", "item_types", "effect_types", "screen_types")
    return {name: list(getattr(game, name)) for name in names}


def _commit() -> str:
    """The code this run uses; "+" marks uncommitted changes."""

    def git(*arguments: str) -> str:
        return subprocess.run(
            ["git", *arguments], cwd=ML, capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        return git("rev-parse", "HEAD") + ("+" if git("status", "--porcelain") else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
