"""Turns the mod's observation into the arrays the policy sees.

Only `pb.Observation` comes in here, never events or telemetry, so nothing hidden can get out.
"""

import numpy as np
from gymnasium import spaces

from sensorai.arrays import FLOAT32, unpack_slots, unpack_vision
from sensorai.v0 import sensorai_pb2 as pb

ROWS, COLUMNS = 18, 32
SLOTS = 41
SCREEN_SLOTS = 90  # a large chest and the inventory below it
MAX_DISTANCE = 128.0
MAX_ADVANCEMENTS = 256
MAX_EFFECTS = 64
MAX_TYPES = 65535
DAY = 24000

BODY = (
    *("health", "hunger", "air", "armor"),
    *("forward", "right", "up", "pitch", "on_ground", "in_water"),
    *("in_reach", "break_progress"),
    *("sky_visible", "time_sin", "time_cos"),
)
# What is known about each slot of an open screen. Distances and positions are in slots, to the
# right and down: from the cursor, and from the middle of the screen.
SLOT_FACTS = (
    *("shown", "count", "durability", "hovered"),
    *("from_cursor_x", "from_cursor_y", "x", "y"),
)
CURSOR = ("x", "y", "carried_count", "carried_durability")


def space() -> spaces.Dict:
    def types(*shape: int) -> spaces.Box:
        return spaces.Box(0, MAX_TYPES, shape, np.int32)

    def numbers(*shape: int, low: float = 0.0) -> spaces.Box:
        return spaces.Box(low, np.inf, shape, np.float32)

    return spaces.Dict(
        {
            "vision_type": types(ROWS, COLUMNS),
            "vision_back_type": types(ROWS, COLUMNS),
            # Distance, light and distance behind; each 0-1.
            "vision": spaces.Box(0, 1, (3, ROWS, COLUMNS), np.float32),
            "crosshair_type": types(1),
            "body": numbers(len(BODY), low=-np.inf),
            "effects": numbers(MAX_EFFECTS),
            "item_type": types(SLOTS),
            "item": numbers(2, SLOTS),  # count / 64, durability
            "selected_slot": spaces.Box(0, 8, (1,), np.int32),
            "screen": types(1),
            # All zero while no inventory screen is open.
            "slot_type": types(SCREEN_SLOTS),
            "slot": numbers(len(SLOT_FACTS), SCREEN_SLOTS, low=-np.inf),
            "carried_type": types(1),
            "cursor": numbers(len(CURSOR), low=-np.inf),
            "task": types(1),
            "advancements": spaces.Box(0, 1, (MAX_ADVANCEMENTS,), np.float32),
        }
    )


def encode(observation: pb.Observation) -> dict[str, np.ndarray]:
    vision = unpack_vision(observation.vision)
    slots = unpack_slots(observation.inventory.slots)
    context = observation.context
    effects = np.zeros(MAX_EFFECTS, np.float32)
    for effect in observation.body.effects:
        effects[effect.type_id] = effect.amplifier + 1
    advancements = np.zeros(MAX_ADVANCEMENTS, np.float32)
    advancements[list(context.unlocked_advancements)] = 1
    scaled = np.stack(
        [vision.distance / MAX_DISTANCE, vision.light / 15.0, vision.back_distance / MAX_DISTANCE]
    )
    return {
        "vision_type": vision.type_id.astype(np.int32),
        "vision_back_type": vision.back_type_id.astype(np.int32),
        "vision": np.clip(scaled, 0, 1, dtype=np.float32),
        "crosshair_type": _one(observation.crosshair.type_id),
        "body": _body(observation),
        "effects": effects,
        "item_type": slots.item_id.astype(np.int32),
        "item": np.stack([slots.count / 64, slots.durability]).astype(np.float32),
        "selected_slot": _one(observation.inventory.selected_hotbar),
        "screen": _one(observation.gui.screen_type),
        **_screen(observation.gui),
        "task": _one(context.task_id),
        "advancements": advancements,
    }


def _screen(gui: pb.Gui) -> dict[str, np.ndarray]:
    types = np.zeros(SCREEN_SLOTS, np.int32)
    facts = np.zeros((len(SLOT_FACTS), SCREEN_SLOTS), np.float32)
    carried_type, cursor = 0, np.zeros(len(CURSOR), np.float32)
    slots = unpack_slots(gui.slots)
    if count := min(len(slots.count), SCREEN_SLOTS):
        x = np.frombuffer(gui.slot_x, FLOAT32)
        y = np.frombuffer(gui.slot_y, FLOAT32)
        types[:count] = slots.item_id[:count]
        facts[:, :count] = np.stack(
            [
                np.ones_like(x),
                slots.count / 64,
                slots.durability,
                np.arange(len(x)) == (gui.hovered_slot if gui.HasField("hovered_slot") else -1),
                x - gui.cursor_x,
                y - gui.cursor_y,
                x,
                y,
            ]
        )[:, :count]
        carried = unpack_slots(gui.carried)
        carried_type = int(carried.item_id[0])
        cursor[:] = gui.cursor_x, gui.cursor_y, carried.count[0] / 64, carried.durability[0]
    return {
        "slot_type": types,
        "slot": facts,
        "carried_type": _one(carried_type),
        "cursor": cursor,
    }


def _one(value: int) -> np.ndarray:
    return np.array([value], np.int32)


def _body(observation: pb.Observation) -> np.ndarray:
    body, crosshair, context = observation.body, observation.crosshair, observation.context
    sky = context.HasField("time_of_day")
    angle = 2 * np.pi * context.time_of_day / DAY
    return np.array(
        [
            body.health / 20,
            body.hunger / 20,
            body.air / 300,
            body.armor / 20,
            body.velocity_forward,
            body.velocity_right,
            body.velocity_up,
            body.pitch / 90,
            body.on_ground,
            body.in_water,
            crosshair.in_reach,
            crosshair.break_progress,
            sky,
            np.sin(angle) if sky else 0,
            np.cos(angle) if sky else 0,
        ],
        np.float32,
    )
