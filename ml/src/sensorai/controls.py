"""The agent's controls, one choice per group per decision, and where its vision rays point."""

import numpy as np

from sensorai.v0 import sensorai_pb2 as pb

# Degrees per decision; the same choices for left/right and up/down.
TURNS = (-45, -20, -8, -3, -1, 0, 1, 3, 8, 20, 45)
STRAIGHT = TURNS.index(0)
# The same choices move the cursor while an inventory screen is open. In slots per decision.
CURSOR_STEPS = (-6, -3, -1, -1 / 3, -1 / 9, 0, 1 / 9, 1 / 3, 1, 3, 6)
# What works in an inventory screen. Sneak is shift, attack and use are the mouse buttons.
IN_SCREEN = ("sneak", "attack", "use", "inventory", "mouse_x", "mouse_y")

# Name and number of choices. Choice 0 does nothing, except for the turns, where STRAIGHT does.
GROUPS = {
    "move": 3,  # none, forward, back
    "strafe": 3,  # none, left, right
    "jump": 2,
    "sneak": 2,
    "sprint": 2,
    "attack": 2,
    "use": 2,
    "drop": 2,
    "hotbar": 10,  # none, 1-9
    "inventory": 2,
    "mouse_x": len(TURNS),
    "mouse_y": len(TURNS),
}
SIZES = np.array(list(GROUPS.values()))
STARTS = dict(zip(GROUPS, np.cumsum(SIZES) - SIZES, strict=True))
NOTHING = np.array([STRAIGHT if name.startswith("mouse") else 0 for name in GROUPS])


def nearest_turn(degrees: float) -> int:
    """The available turn closest to the wanted one."""
    return min(TURNS, key=lambda turn: abs(turn - degrees))


def nearest_step(slots: float) -> int:
    """The number of the choice that moves the cursor closest to this far."""
    return min(range(len(CURSOR_STEPS)), key=lambda i: abs(CURSOR_STEPS[i] - slots))


def uses_cursor(observation: pb.Observation) -> bool:
    """Whether an inventory screen is open, so the mouse moves a cursor and not the camera."""
    return bool(observation.gui.slots.count)


def choices(**wanted: int) -> np.ndarray:
    """An action from choice numbers, with everything else left alone. Turns are in degrees."""
    action = NOTHING.copy()
    for name, value in wanted.items():
        choice = TURNS.index(nearest_turn(value)) if name.startswith("mouse") else int(value)
        action[list(GROUPS).index(name)] = choice
    return action


def point(right: float, down: float, **wanted: int) -> np.ndarray:
    """Like `choices`, for an open screen: moves the cursor about this many slots."""
    action = choices(**wanted)
    action[-2:] = nearest_step(right), nearest_step(down)
    return action


def to_message(action: np.ndarray, cursor: bool = False) -> pb.Action:
    """`cursor` is what `uses_cursor` says about the latest observation."""
    if len(action) != len(GROUPS) or (action < 0).any() or (action >= SIZES).any():
        raise ValueError(f"not a valid action: {action}")
    values = {name: int(choice) for name, choice in zip(GROUPS, action, strict=True)}
    for name in ("mouse_x", "mouse_y"):
        values[name] = (CURSOR_STEPS if cursor else TURNS)[values[name]]
    for name in ("jump", "sneak", "sprint", "attack", "use", "drop", "inventory"):
        values[name] = bool(values[name])
    return pb.Action(**values)


def allowed(observation: pb.Observation, disabled: tuple[str, ...] = ()) -> np.ndarray:
    """One flag per choice, group after group. False for what would do nothing right now."""
    mask = np.ones(SIZES.sum(), bool)
    slots = observation.inventory.slots
    held = observation.inventory.selected_hotbar
    blocked = set(disabled)
    if observation.gui.screen_type:
        usable = IN_SCREEN if uses_cursor(observation) else ("inventory",)
        blocked |= set(GROUPS) - set(usable)
    elif slots.count and slots.count[held] == 0:
        blocked.add("drop")
    for index, (name, size) in enumerate(GROUPS.items()):
        if name in blocked:
            mask[STARTS[name] : STARTS[name] + size] = False
            mask[STARTS[name] + NOTHING[index]] = True
    if "hotbar" not in blocked:
        mask[STARTS["hotbar"] + held + 1] = False  # already selected
    return mask


def enforce(action: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Replaces every choice that isn't allowed by doing nothing."""
    starts = np.array(list(STARTS.values()))
    return np.where(mask[starts + action], action, NOTHING)


def ray_angles(game: pb.HelloReply) -> tuple[np.ndarray, np.ndarray]:
    """How far to turn right and down to aim at each ray, in degrees; shape (height, width).

    Exact while looking level, approximate when looking steeply up or down.
    """
    right, up = np.meshgrid(game.vision_columns, game.vision_rows)
    yaw = np.degrees(np.arctan(right))
    pitch = -np.degrees(np.arctan(up / np.hypot(1, right)))
    return yaw, pitch
