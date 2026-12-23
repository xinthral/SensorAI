"""Agents that don't learn, to compare the learning one with.

An agent answers for all games at once: `act(observations, masks, started, seeds)`, where
`started` marks the games whose episode has just begun and `seeds` are those episodes' seeds.
They get exactly what the policy gets.
"""

from typing import Protocol

import numpy as np

from sensorai import controls
from sensorai.observations import BODY, MAX_DISTANCE
from sensorai.v0 import sensorai_pb2 as pb


class Agent(Protocol):
    def act(
        self,
        observations: dict[str, np.ndarray],
        masks: np.ndarray,
        started: np.ndarray,
        seeds: np.ndarray,
    ) -> np.ndarray: ...


class RandomAgent:
    """Picks every control anew each decision, from the choices that are allowed."""

    def __init__(self, seed: int = 0):
        self.rng = np.random.default_rng(seed)

    def act(self, observations, masks, started, seeds=None) -> np.ndarray:
        draws = self.rng.random(masks.shape) * masks
        ends = np.cumsum(controls.SIZES)[:-1]
        return np.stack([part.argmax(1) for part in np.split(draws, ends, axis=1)], axis=1)


class StickyRandomAgent(RandomAgent):
    """Keeps each choice for a random while, 10 decisions (2 seconds) on average."""

    CHANGE = 0.1

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self._last: np.ndarray | None = None

    def act(self, observations, masks, started, seeds=None) -> np.ndarray:
        fresh = super().act(observations, masks, started)
        if self._last is not None:
            change = self.rng.random(fresh.shape) < self.CHANGE
            change |= started[:, None]
            fresh = np.where(change, fresh, self._last)
        self._last = fresh
        return fresh


class Lumberjack:
    """A scripted agent that walks to the nearest log, chops it and picks up what drops."""

    LOG = "minecraft:oak_log"
    DROP = "entity:minecraft:item"

    def __init__(self, game: pb.HelloReply):
        types = list(game.vision_types)
        self.logs = [i for i, name in enumerate(types) if name.endswith("_log")]
        self.leaves = [i for i, name in enumerate(types) if name.endswith("_leaves")]
        self.drops = [types.index(self.DROP)]
        self.yaw, self.pitch = controls.ray_angles(game)

    def act(self, observations, masks, started, seeds=None) -> np.ndarray:
        games = range(len(started))
        can_attack = masks[:, controls.STARTS["attack"] + 1]
        return np.stack(
            [self.choose({k: v[i] for k, v in observations.items()}, can_attack[i]) for i in games]
        )

    def choose(self, seen: dict[str, np.ndarray], can_attack: bool = True) -> np.ndarray:
        body = dict(zip(BODY, seen["body"].tolist(), strict=True))
        if can_attack and body["in_reach"] and seen["crosshair_type"][0] in self.logs + self.leaves:
            return controls.choices(attack=1)  # stand still and keep hitting
        # A log behind leaves is no use without chopping, but the foot of the trunk is in the open.
        target = (
            self._nearest(seen, self.drops)
            or self._nearest(seen, self.logs, behind=can_attack)
            or self._nearest(seen, self.logs)
        )
        if target is None:
            return controls.choices(mouse_x=20, mouse_y=-90 * body["pitch"])  # look around
        yaw, pitch, distance = target
        facing = abs(yaw) < 20
        stuck = body["forward"] < 0.02
        return controls.choices(
            mouse_x=yaw,
            mouse_y=pitch,
            move=facing and distance > 1,
            jump=facing and distance > 2 and stuck,
        )

    def _nearest(self, seen: dict[str, np.ndarray], type_ids: list[int], behind: bool = True):
        """Turn and distance to the nearest ray that met these types, or None.

        `behind` includes what is seen through leaves or grass.
        """
        front = np.where(np.isin(seen["vision_type"], type_ids), seen["vision"][0], np.inf)
        back = np.where(np.isin(seen["vision_back_type"], type_ids), seen["vision"][2], np.inf)
        if not behind:
            back = np.inf
        distance = np.minimum(front, back)
        ray = np.unravel_index(np.argmin(distance), distance.shape)
        if not np.isfinite(distance[ray]):
            return None
        return float(self.yaw[ray]), float(self.pitch[ray]), float(distance[ray]) * MAX_DISTANCE
