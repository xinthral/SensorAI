"""Agents that don't learn, to compare the learning one with.

An agent answers for all games at once: `act(observations, masks, started, seeds)`, where
`started` marks the games whose episode has just begun and `seeds` are those episodes' seeds.
They get exactly what the policy gets.
"""

from collections.abc import Generator
from typing import Protocol

import numpy as np

from sensorai import controls
from sensorai.controls import choices
from sensorai.observations import BODY, MAX_DISTANCE, SLOT_FACTS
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


class Crafter:
    """A scripted agent that turns logs in its inventory into a wooden pickaxe.

    It makes planks, sticks and a crafting table, places the table, opens it and crafts the pickaxe.
    """

    LOG, PLANKS, STICK = "minecraft:oak_log", "minecraft:oak_planks", "minecraft:stick"
    TABLE = "minecraft:crafting_table"
    INVENTORY, CRAFTING = "minecraft:inventory", "minecraft:crafting"
    RESULT = 0  # this slot's number in both screens
    FIRST_OWN = {INVENTORY: 9, CRAFTING: 10}  # the player's own slots start here
    CLOSE = 0.35  # of a slot, from its middle

    def __init__(self, game: pb.HelloReply):
        self.items = list(game.item_types)
        self.screens = list(game.screen_types)
        self.table = list(game.vision_types).index(self.TABLE)
        self._plays: dict[int, Generator] = {}

    def act(self, observations, masks, started, seeds=None) -> np.ndarray:
        actions = []
        for i, fresh in enumerate(started):
            if fresh or i not in self._plays:
                self._plays[i] = self._play()
                next(self._plays[i])
            actions.append(self._plays[i].send({k: v[i] for k, v in observations.items()}))
        return np.stack(actions)

    def _play(self) -> Generator:
        """Receives what is seen and yields what to do."""
        seen = yield
        seen = yield from self._open(seen, self.INVENTORY, choices(inventory=1))
        seen = yield from self._craft(seen, {1: self.LOG}, whole=True)
        seen = yield from self._craft(seen, {1: self.PLANKS, 3: self.PLANKS})
        seen = yield from self._craft(seen, dict.fromkeys((1, 2, 3, 4), self.PLANKS))
        seen = yield choices(inventory=1)
        seen = yield from self._place_table(seen)
        seen = yield from self._open(seen, self.CRAFTING, choices(use=1))
        pickaxe = dict.fromkeys((1, 2, 3), self.PLANKS) | dict.fromkeys((5, 8), self.STICK)
        yield from self._craft(seen, pickaxe)
        while True:
            yield controls.NOTHING

    def _open(self, seen, screen: str, press: np.ndarray) -> Generator:
        while self.screens[seen["screen"][0]] != screen:
            seen = yield press
            if self.screens[seen["screen"][0]] != screen:
                seen = yield controls.NOTHING  # let go, so the next press counts
        return seen

    def _craft(self, seen, pattern: dict[int, str], whole: bool = False) -> Generator:
        """Fills the grid, one item per slot or `whole` stacks, and takes all that comes out."""
        for item in dict.fromkeys(pattern.values()):
            home = self._find(seen, item)
            seen = yield from self._click(seen, home)
            for slot in (slot for slot, wanted in pattern.items() if wanted == item):
                button = {"attack": 1} if whole else {"use": 1}
                seen = yield from self._click(seen, slot, **button)
            if seen["carried_type"][0]:
                seen = yield from self._click(seen, home)  # put the rest back
        while not seen["slot_type"][self.RESULT]:
            seen = yield controls.NOTHING
        return (yield from self._click(seen, self.RESULT, attack=1, sneak=1))

    def _find(self, seen, item: str) -> int:
        """The slot in the player's own part of the screen with the most of this item."""
        first = self.FIRST_OWN[self.screens[seen["screen"][0]]]
        matches = seen["slot_type"] == self.items.index(item)
        counts = np.where(matches, seen["slot"][SLOT_FACTS.index("count")], 0)
        return first + int(np.argmax(counts[first:]))

    def _click(self, seen, slot: int, **buttons: int) -> Generator:
        buttons = buttons or {"attack": 1}
        x = SLOT_FACTS.index("from_cursor_x")
        while True:
            away = seen["slot"][x : x + 2, slot]
            left = [d - controls.CURSOR_STEPS[controls.nearest_step(d)] for d in away]
            there = max(map(abs, left)) < self.CLOSE
            seen = yield controls.point(*away, **(buttons if there else {}))
            if there:
                return seen

    def _place_table(self, seen) -> Generator:
        """On the ground just ahead, turning a little whenever that spot doesn't work."""
        table = self.items.index(self.TABLE)
        while seen["crosshair_type"][0] != self.table:
            pitch = 90 * seen["body"][BODY.index("pitch")]
            slot = int(np.argmax(seen["item_type"][:9] == table))
            if seen["selected_slot"][0] != slot:
                seen = yield choices(hotbar=slot + 1)
            elif abs(50 - pitch) > 5:
                seen = yield choices(mouse_y=50 - pitch)
            else:
                seen = yield choices(use=1)
                if seen["crosshair_type"][0] != self.table:
                    seen = yield choices(mouse_x=45)
        return seen
