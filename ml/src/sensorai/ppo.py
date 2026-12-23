"""Learns by trial and error with PPO (proximal policy optimization), in one readable file.

`Learner` repeats two steps. `collect` plays all games for a while and notes what happened.
`update` makes choices that turned out better than expected more likely, in small safe steps.
Nothing here knows about Minecraft; any Gymnasium vector environment with dictionary
observations and an `action_mask` in its infos will do.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import torch
from gymnasium.vector import VectorEnv

from sensorai.network import ActorCritic
from sensorai.rewards import DEFAULT_DISCOUNT


@dataclass(frozen=True)
class Settings:
    stretch: int = 215  # decisions the memory is trained on at a time: 43 seconds
    stretches: int = 2  # per game, between updates
    epochs: int = 4  # times each stretch is learned from
    minibatches: int = 4
    learning_rate: float = 3e-4
    discount: float = DEFAULT_DISCOUNT  # must match the environment's
    trace: float = 0.95  # GAE lambda: how far credit reaches back
    clip: float = 0.2  # how much an update may change a choice's probability
    entropy: float = 0.001  # reward for staying undecided, so it keeps exploring
    value_weight: float = 0.5
    max_gradient: float = 0.5
    max_kl: float = 0.03  # ends an update early once behaviour has changed this much


@dataclass
class Batch:
    """What happened, each with shape (time, game, ...)."""

    observations: dict[str, torch.Tensor]
    masks: torch.Tensor
    started: torch.Tensor
    actions: torch.Tensor
    log_probs: torch.Tensor
    values: torch.Tensor
    rewards: torch.Tensor
    done: torch.Tensor
    memories: list[tuple[torch.Tensor, torch.Tensor]]  # at the start of each stretch
    next_values: torch.Tensor


def choose(log_probs: torch.Tensor, noise: torch.Tensor) -> torch.Tensor:
    """Draws one choice per control. `noise` holds uniform random numbers, one per choice."""
    noise = noise.clamp(1e-10, 1 - 1e-7)
    return (log_probs - (-noise.log()).log()).argmax(-1)


def picked(log_probs: torch.Tensor, actions: torch.Tensor) -> torch.Tensor:
    """Log-probability of whole actions: controls are chosen independently."""
    return log_probs.gather(-1, actions[..., None])[..., 0].sum(-1)


class Learner:
    def __init__(
        self,
        network: ActorCritic,
        settings: Settings,
        seed: int = 0,
        on_episode: Callable[[dict], None] = lambda info: None,
    ):
        """`on_episode` gets the final info of every finished episode."""
        self.network = network
        self.settings = settings
        self.on_episode = on_episode
        self.device = network.places.device
        self.optimizer = torch.optim.Adam(network.parameters(), settings.learning_rate, eps=1e-5)
        self.rng = torch.Generator(self.device).manual_seed(seed)
        self.env: VectorEnv | None = None

    def play_in(self, env: VectorEnv) -> None:
        """Starts new episodes in every game."""
        self.env = env
        self._seen, infos = env.reset()
        self._mask = infos["action_mask"]
        self._started = np.ones(env.num_envs, bool)
        self._memory = self.network.begin(env.num_envs)

    @torch.no_grad()
    def collect(self) -> Batch:
        steps, games = self.settings.stretch * self.settings.stretches, self.env.num_envs
        kept: dict[str, list] = {k: [] for k in ("mask", "started", "action", "log", "value")}
        seen, memories = [], []
        rewards = np.zeros((steps, games), np.float32)
        done = np.zeros((steps, games), bool)
        for t in range(steps):
            if t % self.settings.stretch == 0:
                memories.append(self._memory)
            now, mask = self._to_device(self._seen), self._tensor(self._mask)
            started = self._tensor(self._started)
            log_probs, value, self._memory = self._look(now, mask, started, self._memory)
            action = choose(
                log_probs, torch.rand(log_probs.shape, generator=self.rng, device=self.device)
            )
            seen.append(now)
            for name, x in (
                ("mask", mask),
                ("started", started),
                ("action", action),
                ("log", picked(log_probs, action)),
                ("value", value),
            ):
                kept[name].append(x)
            self._seen, rewards[t], terminated, truncated, infos = self.env.step(
                action.cpu().numpy()
            )
            self._mask = infos["action_mask"]
            self._started = done[t] = terminated | truncated
            if truncated.any():
                rewards[t] += self._cut_short(truncated, infos["final_obs"], mask)
            for i in np.flatnonzero(done[t]):
                self.on_episode(infos["final_info"][i])
        _, next_value, _ = self._look(
            self._to_device(self._seen),
            self._tensor(self._mask),
            self._tensor(self._started),
            self._memory,
        )
        if not np.isfinite(rewards).all():
            raise FloatingPointError("a reward is not a number")
        return Batch(
            {name: torch.stack([s[name] for s in seen]) for name in seen[0]},
            *(torch.stack(kept[k]) for k in ("mask", "started", "action", "log", "value")),
            self._tensor(rewards),
            self._tensor(done),
            memories,
            next_value,
        )

    def _cut_short(self, truncated: np.ndarray, final: np.ndarray, mask) -> np.ndarray:
        """What was still to come in episodes that only ran out of time."""
        last = {name: x.copy() for name, x in self._seen.items()}
        for i in np.flatnonzero(truncated):
            for name, x in final[i].items():
                last[name][i] = x
        going = torch.zeros(len(truncated), dtype=torch.bool, device=self.device)
        _, value, _ = self._look(self._to_device(last), mask, going, self._memory)
        return self.settings.discount * value.cpu().numpy() * truncated

    def update(self, batch: Batch) -> dict[str, float]:
        """Returns numbers that show whether learning is healthy."""
        s = self.settings
        advantages = self._advantages(batch)
        returns = advantages + batch.values
        spread = returns.var()
        explained = 1 - (returns - batch.values).var() / spread if spread > 0 else torch.zeros(())
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

        games = batch.rewards.shape[1]
        stretches = [(i, game) for i in range(s.stretches) for game in range(games)]
        sums: dict[str, float] = {}
        updates, stop = 0, False
        for _ in range(s.epochs):
            order = torch.randperm(len(stretches), generator=self.rng, device=self.device).tolist()
            for part in np.array_split(order, min(s.minibatches, len(order))):
                report = self._learn(batch, advantages, returns, [stretches[i] for i in part])
                updates += 1
                for name, x in report.items():
                    sums[name] = sums.get(name, 0.0) + x
                stop = report["kl"] > s.max_kl
                if stop:
                    break
            if stop:
                break
        report = {name: x / updates for name, x in sums.items()}
        return report | {"explained_variance": explained.item(), "updates": updates}

    def _learn(self, batch: Batch, advantages, returns, stretches) -> dict[str, float]:
        s = self.settings

        def cut(x: torch.Tensor) -> torch.Tensor:
            """The chosen stretches next to each other: (time, stretch, ...)."""
            return torch.stack([x[i * s.stretch : (i + 1) * s.stretch, g] for i, g in stretches], 1)

        memory = tuple(
            torch.cat([batch.memories[i][part][:, g : g + 1] for i, g in stretches], 1)
            for part in range(2)
        )
        log_probs, values, _ = self.network(
            {name: cut(x) for name, x in batch.observations.items()},
            cut(batch.masks),
            cut(batch.started),
            memory,
        )
        change = picked(log_probs, cut(batch.actions)) - cut(batch.log_probs)
        ratio, advantage = change.exp(), cut(advantages)
        limited = ratio.clamp(1 - s.clip, 1 + s.clip)
        policy_loss = -torch.min(ratio * advantage, limited * advantage).mean()
        value_loss = (values - cut(returns)).pow(2).mean()
        entropy = -(log_probs.exp() * log_probs).sum((-1, -2)).mean()
        loss = policy_loss + s.value_weight * value_loss - s.entropy * entropy
        if not math.isfinite(loss.item()):
            raise FloatingPointError("the loss is not a number")
        self.optimizer.zero_grad()
        loss.backward()
        gradient = torch.nn.utils.clip_grad_norm_(self.network.parameters(), s.max_gradient)
        self.optimizer.step()
        with torch.no_grad():
            report = {
                "policy_loss": policy_loss,
                "value_loss": value_loss,
                "entropy": entropy,
                "kl": (ratio - 1 - change).mean(),
                "clipped": ((ratio - 1).abs() > s.clip).float().mean(),
                "gradient": gradient,
            }
            return {name: x.item() for name, x in report.items()}

    def _advantages(self, batch: Batch) -> torch.Tensor:
        """How much better each choice turned out than expected (GAE)."""
        s = self.settings
        going = (~batch.done).float()
        advantages = torch.zeros_like(batch.rewards)
        following, advantage = batch.next_values, torch.zeros_like(batch.next_values)
        for t in reversed(range(len(batch.rewards))):
            error = batch.rewards[t] + s.discount * following * going[t] - batch.values[t]
            advantage = error + s.discount * s.trace * going[t] * advantage
            advantages[t] = advantage
            following = batch.values[t]
        return advantages

    def _look(self, observations, mask, started, memory):
        """One moment, without the time dimension."""
        log_probs, value, memory = self.network(
            {name: x[None] for name, x in observations.items()}, mask[None], started[None], memory
        )
        return log_probs[0], value[0], memory

    def _tensor(self, x: np.ndarray) -> torch.Tensor:
        return torch.as_tensor(x).to(self.device)

    def _to_device(self, observations: dict[str, np.ndarray]) -> dict[str, torch.Tensor]:
        return {name: self._tensor(x) for name, x in observations.items()}

    def state_dict(self) -> dict:
        return {
            "network": self.network.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "rng": self.rng.get_state(),
        }

    def load_state_dict(self, state: dict) -> None:
        self.network.load_state_dict(state["network"])
        self.optimizer.load_state_dict(state["optimizer"])
        self.rng.set_state(state["rng"].cpu())
