"""A tiny stand-in for the game, for testing the Python side without Minecraft.

`FakeGame` is used in place of a `Bridge`. It has fenced grass, bare tree trunks to chop and items
to collect, with rough distances and timings. It has no jumping, leaves, crafting or mobs.
"""

import math

import numpy as np

from sensorai.arrays import SlotArrays, VisionArrays, pack_slots, pack_vision
from sensorai.bridge import BridgeError
from sensorai.observations import COLUMNS, ROWS, SLOTS
from sensorai.v0 import sensorai_pb2 as pb

GRASS, LOG, LEAVES, DROP = "grass_block", "oak_log", "oak_leaves", "item"
VISION_TYPES = ["", "sensorai:dark", *(f"minecraft:{x}" for x in (GRASS, LOG, LEAVES))]
VISION_TYPES.append(f"entity:minecraft:{DROP}")
# Never seen here, but lessons for natural worlds name them.
OTHER_WOOD = ("birch", "spruce", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak")
VISION_TYPES += [f"minecraft:{wood}_log" for wood in OTHER_WOOD]
ITEM_TYPES = ["", "minecraft:oak_log"]
GRASS_ID, LOG_ID, DROP_ID = 2, 3, 5

TICKS = 4
EYE = 1.62
WALK, SPRINT = 0.216, 0.28  # blocks per tick
REACH = 4.5
TRUNK_RADIUS, TRUNK_HEIGHT = 0.5, 4
DROP_RADIUS, DROP_HEIGHT = 0.2, 0.4
CHOP_TICKS = 60
PICKUP_RANGE, PICKUP_DELAY = 1.4, 10
DEFAULT_SIZE = 24


class FakeGame:
    def __init__(self):
        # 70 degrees high on a 16:9 screen, evenly spaced; the mod packs them closer in the middle.
        high = math.tan(math.radians(35))
        rows = high * np.linspace(1, -1, ROWS)
        columns = high * 16 / 9 * np.linspace(-1, 1, COLUMNS)
        self.game = pb.HelloReply(
            schema_version=pb.SCHEMA_VERSION_CURRENT,
            mod_version="fake",
            vision_types=VISION_TYPES,
            item_types=ITEM_TYPES,
            effect_types=[""],
            screen_types=["", "minecraft:inventory"],
            vision_columns=columns,
            vision_rows=rows,
        )
        right, up = (a.ravel() for a in np.meshgrid(columns, rows))
        # The crosshair is one more ray at the end.
        self._rays = np.append(right, 0.0), np.append(up, 0.0)
        self._replies: list = []
        self._alive = False
        self._pending_damage = 0.0

    # The same calls as Bridge.

    def reset(self, request: pb.ResetRequest | None = None) -> pb.ResetReply:
        self.send_reset(request or pb.ResetRequest())
        return self.receive_reset()

    def send_reset(self, request: pb.ResetRequest) -> None:
        rng = np.random.default_rng(request.seed)
        self._half = (request.area.size or DEFAULT_SIZE) / 2
        self._task = request.task_id
        self._place = np.zeros(2)
        self._yaw, self._pitch = float(rng.uniform(0, 2 * np.pi)), 0.0
        self._health, self._items, self._tick = 20.0, 0, 0
        self._chopped, self._chopping = 0, None
        self._speed = np.zeros(2)
        trunks: list[tuple[float, float]] = []
        while len(trunks) < request.area.trees:
            spot = tuple(rng.uniform(-self._half + 1, self._half - 1, 2).tolist())
            if all(math.dist(spot, other) > 2.5 for other in [(0, 0), *trunks]):
                trunks.append(spot)
        self._trunks = trunks
        self._standing = np.ones((len(trunks), TRUNK_HEIGHT), bool)  # which logs are left
        self._drops: list[tuple[float, float, int]] = []  # x, z, tick it can be picked up
        self._alive = True
        self._replies.append(
            pb.ResetReply(observation=self._observe(), telemetry=self._telemetry())
        )

    def receive_reset(self) -> pb.ResetReply:
        return self._replies.pop(0)

    def step(self, action: pb.Action) -> pb.StepReply:
        self.send_step(action)
        return self.receive_step()

    def send_step(self, action: pb.Action) -> None:
        if not self._alive:
            raise BridgeError("the player is dead; reset first")
        events: list[pb.Event] = []
        self._tick += TICKS
        self._yaw += math.radians(action.mouse_x)
        self._pitch = min(90.0, max(-90.0, self._pitch + action.mouse_y))
        self._walk(action)
        self._chop(action.attack, events)
        self._pick_up(events)
        self._hurt(events)
        self._replies.append(
            pb.StepReply(
                observation=self._observe(),
                events=events,
                telemetry=self._telemetry(),
                dead=not self._alive,
            )
        )

    def receive_step(self) -> pb.StepReply:
        return self._replies.pop(0)

    def set_reply_timeout(self, seconds: float) -> None:
        pass

    def close(self) -> None:
        pass

    # For tests.

    def strike(self, amount: float) -> None:
        """Hurts the player during the next step."""
        self._pending_damage += amount

    # The world.

    def _event(self, **kind) -> pb.Event:
        return pb.Event(tick=self._tick, **kind)

    def _walk(self, action: pb.Action) -> None:
        ahead = {1: 1, 2: -1}.get(action.move, 0)
        right = {1: -1, 2: 1}.get(action.strafe, 0)
        self._speed = np.zeros(2)
        if ahead or right:
            speed = SPRINT if action.sprint and ahead > 0 else WALK
            self._speed = speed * np.array([ahead, right]) / math.hypot(ahead, right)
        sin, cos = math.sin(self._yaw), math.cos(self._yaw)
        blocking = self._standing[:, :2].any(1)
        solid = [x for x, blocks in zip(self._trunks, blocking, strict=True) if blocks]
        for _ in range(TICKS):
            step = self._speed @ np.array([[sin, cos], [cos, -sin]])
            place = np.clip(self._place + step, -self._half, self._half)
            if any(math.dist(place, x) < TRUNK_RADIUS + 0.3 for x in solid):
                self._speed = np.zeros(2)
                break
            self._place = place

    def _chop(self, attack: bool, events: list[pb.Event]) -> None:
        distance, target = self._aim(*self._cast(self._crosshair()))
        log = target if attack and distance <= REACH and isinstance(target, tuple) else None
        if log is None or log != self._chopping:
            self._chopped = 0
        self._chopping = log
        if log is None:
            return
        self._chopped += TICKS
        if self._chopped >= CHOP_TICKS:
            self._standing[log] = False
            self._drops.append((*self._trunks[log[0]], self._tick + PICKUP_DELAY))
            self._chopped, self._chopping = 0, None
            events.append(self._event(block_broken=pb.BlockEvent(block="minecraft:oak_log")))

    def _pick_up(self, events: list[pb.Event]) -> None:
        for drop in list(self._drops):
            x, z, ready = drop
            if self._tick >= ready and math.dist(self._place, (x, z)) < PICKUP_RANGE:
                self._drops.remove(drop)
                self._items += 1
                item = pb.ItemEvent(item="minecraft:oak_log", count=1)
                events.append(self._event(item_picked_up=item))

    def _hurt(self, events: list[pb.Event]) -> None:
        lost = min(self._pending_damage, self._health)
        self._pending_damage = 0.0
        if lost:
            self._health -= lost
            damage = pb.DamageTaken(amount=lost, source="minecraft:generic")
            events.append(self._event(damage_taken=damage))
            if self._health <= 0:
                self._alive = False
                events.append(self._event(death=pb.Death(cause="minecraft:generic")))

    def _crosshair(self) -> tuple[np.ndarray, np.ndarray]:
        return self._rays[0][-1:], self._rays[1][-1:]

    def _cast(self, rays: tuple[np.ndarray, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        """Distance and number of what each ray meets.

        Numbers: -1 nothing, 0 grass, then every log, trunk by trunk, then the drops.
        """
        right, up = rays
        pitch, yaw = math.radians(self._pitch), self._yaw
        ahead = up * math.sin(pitch) + math.cos(pitch)
        up = up * math.cos(pitch) - math.sin(pitch)
        length = np.sqrt(up**2 + ahead**2 + right**2)
        x = (ahead * math.sin(yaw) + right * math.cos(yaw)) / length
        z = (ahead * math.cos(yaw) - right * math.sin(yaw)) / length
        up = up / length
        with np.errstate(divide="ignore", invalid="ignore"):
            ground = np.where(up < 0, -EYE / up, np.inf)
            nearest, index = ground, np.where(np.isfinite(ground), 0, -1)
            spots = [*self._trunks, *((a, b) for a, b, _ in self._drops)]
            if not spots:
                return nearest, index
            # One row per trunk or drop: where each ray enters that upright cylinder.
            trunks = len(self._trunks)
            a, b = (np.array(spots) - self._place).T[:, :, None]
            radius = np.full((len(spots), 1), DROP_RADIUS)
            radius[:trunks] = TRUNK_RADIUS
            flat = x**2 + z**2
            along = (a * x + b * z) / flat
            hit = along - np.sqrt((radius**2 - (a**2 + b**2 - along**2 * flat)) / flat)
            height = EYE + hit * up
            met = hit > 0
            level = np.clip(np.nan_to_num(height[:trunks]), 0, TRUNK_HEIGHT - 1e-6).astype(int)
            rows = np.arange(trunks)[:, None]
            met[:trunks] &= (height[:trunks] >= 0) & (height[:trunks] < TRUNK_HEIGHT)
            met[:trunks] &= self._standing[rows, level]
            met[trunks:] &= (height[trunks:] >= 0) & (height[trunks:] < DROP_HEIGHT)
            hit = np.where(met, hit, np.inf)
        first = hit.argmin(0)
        distance = hit[first, np.arange(len(first))]
        numbers = np.empty(hit.shape, int)
        numbers[:trunks] = 1 + rows * TRUNK_HEIGHT + level
        numbers[trunks:] = 1 + trunks * TRUNK_HEIGHT + np.arange(len(spots) - trunks)[:, None]
        closer = distance < nearest
        number = numbers[first, np.arange(len(first))]
        return np.where(closer, distance, nearest), np.where(closer, number, index)

    def _aim(self, distance: np.ndarray, index: np.ndarray) -> tuple[float, tuple | int]:
        """Distance and what the last ray is on: a log (trunk, height), or a type number."""
        i = int(index[-1])
        if 1 <= i <= self._standing.size:
            return float(distance[-1]), divmod(i - 1, TRUNK_HEIGHT)
        return float(distance[-1]), GRASS_ID if i == 0 else 0 if i < 0 else DROP_ID

    def _observe(self) -> pb.Observation:
        distance, index = self._cast(self._rays)
        reach, target = self._aim(distance, index)
        distance, index = (a[:-1].reshape(ROWS, COLUMNS) for a in (distance, index))
        logs = self._standing.size
        kinds = np.array([0, GRASS_ID, *[LOG_ID] * logs, *[DROP_ID] * len(self._drops)])
        nothing = np.zeros((ROWS, COLUMNS))
        vision = VisionArrays(
            kinds[index + 1],
            np.where(index < 0, 0, distance),
            np.where(index < 0, 0, 15),
            nothing,
            nothing,
        )
        items, counts = np.zeros(SLOTS), np.zeros(SLOTS)
        if self._items:
            items[0], counts[0] = 1, self._items
        near = reach <= REACH
        return pb.Observation(
            vision=pack_vision(vision),
            crosshair=pb.Crosshair(
                type_id=LOG_ID if isinstance(target, tuple) else target,
                in_reach=near and target != DROP_ID,
                break_progress=self._chopped / CHOP_TICKS,
            ),
            body=pb.Body(
                health=self._health,
                hunger=20,
                air=300,
                velocity_forward=self._speed[0],
                velocity_right=self._speed[1],
                pitch=self._pitch,
                on_ground=True,
            ),
            inventory=pb.Inventory(slots=pack_slots(SlotArrays(items, counts, np.ones(SLOTS)))),
            gui=pb.Gui(),
            context=pb.Context(task_id=self._task, time_of_day=1000 + self._tick),
        )

    def _telemetry(self) -> pb.Telemetry:
        x, z = self._place
        telemetry = pb.Telemetry(x=x, z=z, client_tick=self._tick, server_tick=self._tick)
        if self._standing.any():
            trunk, height = self._standing.nonzero()
            spots = np.array(self._trunks)[trunk]
            to = np.column_stack([spots[:, 0] - x, spots[:, 1] - z, height + 0.5 - EYE])
            distances = np.linalg.norm(to, axis=1)
            i = distances.argmin()
            pitch = math.radians(self._pitch)
            flat = math.cos(pitch)
            view = (flat * math.sin(self._yaw), flat * math.cos(self._yaw), -math.sin(pitch))
            cosine = np.clip(to[i] @ view / distances[i], -1, 1)
            telemetry.target_distance = max(0.0, distances[i] - TRUNK_RADIUS)
            telemetry.target_angle = math.degrees(math.acos(cosine))
        return telemetry
