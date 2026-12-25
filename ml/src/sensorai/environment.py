"""The learning environment, in the form Gymnasium trainers expect.

`SensorAIEnv` wraps one game. `SensorAIVectorEnv` steps several at the same time.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import gymnasium
import numpy as np
from gymnasium import spaces
from gymnasium.vector import AutoresetMode, VectorEnv
from gymnasium.vector.utils import batch_space, create_empty_array

from sensorai import controls, observations
from sensorai.bridge import Bridge
from sensorai.lessons import Lesson
from sensorai.rewards import DEFAULT_DISCOUNT, RewardEngine
from sensorai.v0 import sensorai_pb2 as pb


@dataclass(frozen=True)
class Assignment:
    """What the next episode should be."""

    lesson: Lesson
    seed: int
    hint_scale: float = 1.0


@dataclass
class Result:
    observation: dict[str, np.ndarray]
    reward: float
    terminated: bool
    truncated: bool
    info: dict


class Episode:
    """The rules of one game's episodes: requests out, replies in, rewards and endings."""

    def __init__(self, vision_types: list[str], discount: float = DEFAULT_DISCOUNT):
        self._types = vision_types
        self._discount = discount
        self._engines: dict[str, RewardEngine] = {}
        self.assignment: Assignment | None = None
        self._world: int | None = None  # the natural world we had made, if any

    def begin(self, assignment: Assignment) -> pb.ResetRequest:
        self.assignment = assignment
        lesson = assignment.lesson
        if lesson.name not in self._engines:
            self._engines[lesson.name] = RewardEngine(lesson, self._types, self._discount)
        self._engine = self._engines[lesson.name]
        request = lesson.reset_request(assignment.seed)
        world = lesson.world_of(assignment.seed)
        if world is not None and world != self._world:
            request.kind = pb.ResetRequest.KIND_HARD
            request.world_seed = world
            self._world = world
        return request

    def began(self, reply: pb.ResetReply) -> tuple[dict[str, np.ndarray], dict]:
        self._engine.reset(reply, self.assignment.hint_scale)
        self._decisions = self._idle = 0
        self._totals: Counter[str] = Counter()
        self._look(reply.observation)
        return observations.encode(reply.observation), {"action_mask": self._mask}

    def request(self, action: np.ndarray) -> pb.Action:
        action = controls.enforce(np.asarray(action), self._mask)
        return controls.to_message(action, self._cursor)

    def advance(self, reply: pb.StepReply) -> Result:
        lesson = self.assignment.lesson
        self._look(reply.observation)
        self._decisions += 1
        success = not reply.dead and self._succeeded(reply)
        parts = self._engine.step(reply, success)
        self._totals.update(parts)
        self._idle = 0 if {"first", "advancement", "success"} & set(parts) else self._idle + 1
        idle_too_long = lesson.max_idle_decisions and self._idle >= lesson.max_idle_decisions
        terminated = success or reply.dead
        truncated = not terminated and bool(
            self._decisions >= lesson.max_decisions or idle_too_long
        )
        # Everything here is for rewards, logs and debugging, never for the policy.
        info = {
            "action_mask": self._mask,
            "events": list(reply.events),
            "telemetry": reply.telemetry,
        }
        if terminated or truncated:
            causes = [e.death.cause for e in reply.events if e.HasField("death")]
            info["episode"] = {
                "lesson": lesson.name,
                "seed": self.assignment.seed,
                "success": success,
                "decisions": self._decisions,
                "reward": sum(self._totals.values()),
                "reward_parts": dict(self._totals),
                "death": (causes or ["unknown"])[0] if reply.dead else None,
            }
        return Result(
            observations.encode(reply.observation),
            float(sum(parts.values())),
            terminated,
            truncated,
            info,
        )

    def _look(self, seen: pb.Observation) -> None:
        self._mask = controls.allowed(seen, self.assignment.lesson.disabled)
        self._cursor = controls.uses_cursor(seen)

    def _succeeded(self, reply: pb.StepReply) -> bool:
        success = self.assignment.lesson.success
        if success.crosshair_on_target:
            crosshair = reply.observation.crosshair
            if crosshair.in_reach and crosshair.type_id in self._engine.targets:
                return True
        return any(
            (e.HasField("item_picked_up") and e.item_picked_up.item in success.picked_up)
            or (e.HasField("item_crafted") and e.item_crafted.item in success.crafted)
            for e in reply.events
        )


class SensorAIEnv(gymnasium.Env):
    """One game, one lesson. The seed given to `reset` decides the trees and start direction."""

    metadata = {"render_modes": []}

    def __init__(self, bridge: Bridge, lesson: Lesson, discount: float = DEFAULT_DISCOUNT):
        self.observation_space = observations.space()
        self.action_space = spaces.MultiDiscrete(controls.SIZES)
        self.bridge = bridge
        self.lesson = lesson
        self.hint_scale = 1.0
        self._episode = Episode(list(bridge.game.vision_types), discount)

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        area_seed = seed if seed is not None else int(self.np_random.integers(2**31))
        request = self._episode.begin(Assignment(self.lesson, area_seed, self.hint_scale))
        return self._episode.began(self.bridge.reset(request))

    def step(self, action: np.ndarray):
        result = self._episode.advance(self.bridge.step(self._episode.request(action)))
        return (
            result.observation,
            result.reward,
            result.terminated,
            result.truncated,
            result.info,
        )


class SensorAIVectorEnv(VectorEnv):
    """Several games stepped together. A finished episode is replaced within the same step.

    `assign` is called for every new episode with the game's index, so a curriculum can choose
    the lesson and an evaluation can hand out its seeds. When an episode ends, `infos["final_obs"]`
    and `infos["final_info"]` hold its last observation and info.
    """

    metadata = {"autoreset_mode": AutoresetMode.SAME_STEP}

    def __init__(
        self,
        bridges: list[Bridge],
        assign: Callable[[int], Assignment],
        discount: float = DEFAULT_DISCOUNT,
    ):
        self.num_envs = len(bridges)
        self.single_observation_space = observations.space()
        self.single_action_space = spaces.MultiDiscrete(controls.SIZES)
        self.observation_space = batch_space(self.single_observation_space, self.num_envs)
        self.action_space = batch_space(self.single_action_space, self.num_envs)
        self.bridges = bridges
        self.assign = assign
        self._episodes = [Episode(list(b.game.vision_types), discount) for b in bridges]

    @property
    def seeds(self) -> np.ndarray:
        """Each game's current episode seed. For repeatable choices and logs, not the policy."""
        return np.array([episode.assignment.seed for episode in self._episodes])

    def reset(self, *, seed=None, options=None):
        """Seeds come from `assign`, so `seed` only affects `np_random`."""
        super().reset(seed=seed)
        observed, infos = self._new_episodes(range(self.num_envs))
        batch = {}
        for i in range(self.num_envs):
            batch = self._add_info(batch, infos[i], i)
        return self._stack([observed[i] for i in range(self.num_envs)]), batch

    def step(self, actions: np.ndarray):
        for bridge, episode, action in zip(self.bridges, self._episodes, actions, strict=True):
            bridge.send_step(episode.request(action))
        results = [
            episode.advance(bridge.receive_step())
            for bridge, episode in zip(self.bridges, self._episodes, strict=True)
        ]
        finished = [i for i, r in enumerate(results) if r.terminated or r.truncated]
        observed, infos = self._new_episodes(finished)
        batch: dict = {}
        for i, result in enumerate(results):
            info = result.info
            if i in observed:
                info = infos[i] | {"final_obs": result.observation, "final_info": result.info}
                result.observation = observed[i]
            for key in ("final_info", "events", "telemetry"):
                # Kept whole, not merged key by key.
                if key in info:
                    column = batch.setdefault(key, np.full(self.num_envs, None, object))
                    column[i] = info.pop(key)
            batch = self._add_info(batch, info, i)
        return (
            self._stack([r.observation for r in results]),
            np.array([r.reward for r in results], np.float32),
            np.array([r.terminated for r in results]),
            np.array([r.truncated for r in results]),
            batch,
        )

    def close_extras(self, **kwargs) -> None:
        for bridge in self.bridges:
            bridge.close()

    def _new_episodes(self, games) -> tuple[dict, dict]:
        for i in games:
            self.bridges[i].send_reset(self._episodes[i].begin(self.assign(i)))
        observed, infos = {}, {}
        for i in games:
            observed[i], infos[i] = self._episodes[i].began(self.bridges[i].receive_reset())
        return observed, infos

    def _stack(self, items: list[dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
        batch = create_empty_array(self.single_observation_space, self.num_envs)
        for key, column in batch.items():
            for i, item in enumerate(items):
                column[i] = item[key]
        return batch
