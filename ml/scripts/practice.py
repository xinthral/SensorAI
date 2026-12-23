"""Practice tests that the trainer must pass before it touches Minecraft. Runs one seed.

Usage:
  uv run python scripts/practice.py cartpole --seed 0
  uv run python scripts/practice.py trees --seed 0      the fake tree world, C0 then C1
"""

import argparse
import statistics
import sys
import time

import gymnasium
import numpy as np
import torch
from gymnasium.vector import AutoresetMode, SyncVectorEnv
from gymnasium.wrappers import RecordEpisodeStatistics
from torch import nn

from sensorai.fake import FakeGame
from sensorai.network import ActorCritic
from sensorai.ppo import Learner, Settings
from sensorai.training import RUNS, Config, Trainer

CARTPOLE_SOLVED = 475  # of 500, averaged over 100 episodes: the task's own rule
CARTPOLE_LIMIT = 1_500_000
TREES_LIMIT = 4_000_000


class HiddenSpeeds(gymnasium.Wrapper):
    """CartPole that shows positions only, so the speeds must be worked out from memory."""

    def __init__(self, env: gymnasium.Env):
        super().__init__(env)
        box = gymnasium.spaces.Box(-np.inf, np.inf, (2,), np.float32)
        self.observation_space = gymnasium.spaces.Dict({"seen": box})
        self.action_space = gymnasium.spaces.MultiDiscrete([2])

    def reset(self, **options):
        seen, info = self.env.reset(**options)
        return self._hide(seen), info | {"action_mask": np.ones(2, bool)}

    def step(self, action):
        seen, reward, terminated, truncated, info = self.env.step(int(action[0]))
        info = info | {"action_mask": np.ones(2, bool)}
        return self._hide(seen), reward * 0.01, terminated, truncated, info

    def _hide(self, seen: np.ndarray) -> dict[str, np.ndarray]:
        return {"seen": seen[[0, 2]] * np.float32([1, 5])}


class SmallEncoder(nn.Module):
    width = 64

    def __init__(self):
        super().__init__()
        self.layer = nn.Sequential(nn.Linear(2, self.width), nn.Tanh())

    def forward(self, seen: dict[str, torch.Tensor]) -> torch.Tensor:
        return self.layer(seen["seen"])


class FinalInfos(gymnasium.vector.VectorWrapper):
    """Hands over final infos per game, as our own environment does."""

    def step(self, actions):
        *result, infos = self.env.step(actions)
        if "final_info" in infos:
            lengths = infos["final_info"]["episode"]["l"]
            infos["final_info"] = [{"length": int(n)} for n in lengths]
        return *result, infos


def cartpole(seed: int) -> bool:
    torch.set_num_threads(2)
    torch.manual_seed(seed)
    games = 8
    env = FinalInfos(
        SyncVectorEnv(
            [lambda: HiddenSpeeds(RecordEpisodeStatistics(gymnasium.make("CartPole-v1")))] * games,
            autoreset_mode=AutoresetMode.SAME_STEP,
        )
    )
    env.reset(seed=seed)
    lengths: list[int] = []
    settings = Settings(stretch=128, stretches=1, learning_rate=1e-3, entropy=0.001)
    network = ActorCritic(SmallEncoder(), np.array([2]), memory=64)
    learner = Learner(network, settings, seed, lambda info: lengths.append(info["length"]))
    learner.play_in(env)
    decisions, started, mean = 0, time.perf_counter(), 0.0
    while decisions < CARTPOLE_LIMIT and mean < CARTPOLE_SOLVED:
        batch = learner.collect()
        report = learner.update(batch)
        decisions += batch.rewards.numel()
        mean = statistics.fmean(lengths[-100:]) if len(lengths) >= 100 else 0.0
        if decisions % (100 * batch.rewards.numel()) == 0:
            health = ", ".join(f"{name} {x:.3g}" for name, x in report.items())
            print(f"{decisions:,}: {mean:.0f} of 500; {health}", flush=True)
    print(
        f"cartpole seed {seed}: {mean:.0f} of 500 after {decisions:,} decisions, "
        f"{time.perf_counter() - started:.0f} s",
        flush=True,
    )
    return mean >= CARTPOLE_SOLVED


def trees(seed: int, games: int, limit: int) -> bool:
    torch.set_num_threads(2)
    folder = RUNS / f"practice-trees-{seed}-{time.strftime('%Y%m%d-%H%M%S')}"
    config = Config(seed=seed, decisions_between_tests=50_000)
    # Random agents almost never chop the fake trees either.
    trainer = Trainer([FakeGame() for _ in range(games)], folder, config, {"c1_chop_tree": 0.01})
    started = time.perf_counter()
    rounds = 0
    while not trainer.curriculum.finished and trainer.decisions < limit:
        report = trainer.step()
        rounds += 1
        if rounds % 5 == 0:
            recent = [
                e for e in trainer._episodes if e["lesson"] == trainer.curriculum.current.name
            ]
            success = statistics.fmean(e["success"] for e in recent) if recent else 0
            keys = ("entropy", "kl", "explained_variance", "decisions_per_second")
            health = ", ".join(f"{k} {report[k]:.3g}" for k in keys)
            print(
                f"{trainer.decisions:,} {trainer.curriculum.current.name}: {success:.0%}; {health}",
                flush=True,
            )
    trainer.save()
    tests = ", ".join(f"{s.lesson} {s.success:.0%} at {n:,}" for n, s in trainer.scores)
    print(
        f"trees seed {seed}: {'passed' if trainer.curriculum.finished else 'not passed'} after "
        f"{trainer.decisions:,} decisions, {time.perf_counter() - started:.0f} s; tests: {tests}; "
        f"{trainer.learner.network.parameter_count():,} parameters; "
        f"{torch.cuda.max_memory_reserved() / 1024**3 if torch.cuda.is_available() else 0:.2f} GB",
        flush=True,
    )
    return trainer.curriculum.finished


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=["cartpole", "trees"])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--games", type=int, default=16)
    parser.add_argument("--limit", type=int, default=TREES_LIMIT)
    options = parser.parse_args()
    if options.task == "cartpole":
        sys.exit(not cartpole(options.seed))
    sys.exit(not trees(options.seed, options.games, options.limit))
