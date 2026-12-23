import numpy as np
import pytest

from sensorai.arrays import SlotArrays, pack_slots
from sensorai.controls import (
    CURSOR_STEPS,
    GROUPS,
    IN_SCREEN,
    STARTS,
    TURNS,
    allowed,
    nearest_turn,
    point,
    ray_angles,
    to_message,
    uses_cursor,
)
from sensorai.fake import FakeGame
from sensorai.observations import SLOT_FACTS, encode
from sensorai.v0 import sensorai_pb2 as pb


def test_turns_are_symmetric_and_include_standing_still():
    assert len(TURNS) == 11
    assert tuple(-t for t in reversed(TURNS)) == TURNS
    assert 0 in TURNS


def test_nearest_turn():
    assert nearest_turn(0.4) == 0
    assert nearest_turn(-90) == -45
    assert nearest_turn(12) == 8


def test_ray_angles_point_right_and_down():
    game = pb.HelloReply(vision_columns=[-1, 0, 1], vision_rows=[1, -1])
    yaw, pitch = ray_angles(game)
    assert yaw.shape == pitch.shape == (2, 3)
    np.testing.assert_allclose(yaw[0], [-45, 0, 45])
    np.testing.assert_allclose(pitch[:, 1], [-45, 45])


def screen(slots: int = 2, **gui) -> pb.Observation:
    """An inventory screen with items 1, 2, ... in a row, starting left of the middle."""
    numbers = np.arange(slots)
    packed = pack_slots(SlotArrays(numbers + 1, numbers + 1, np.ones(slots)))
    places = {"slot_x": (numbers - 1).astype("<f4").tobytes(), "slot_y": bytes(4 * slots)}
    carried = pack_slots(SlotArrays(np.array([7]), np.array([32]), np.ones(1)))
    settings = {"screen_type": 1, "slots": packed, "carried": carried} | places | gui
    return pb.Observation(gui=pb.Gui(**settings))


def allowed_groups(observation: pb.Observation) -> set[str]:
    mask = allowed(observation)
    return {name for name, size in GROUPS.items() if mask[STARTS[name] :][:size].sum() > 1}


def test_an_inventory_screen_takes_the_mouse_and_clicks():
    assert allowed_groups(screen()) == set(IN_SCREEN)
    assert allowed_groups(pb.Observation(gui=pb.Gui(screen_type=9))) == {"inventory"}


def test_the_mouse_moves_the_cursor_only_in_a_screen():
    action = point(3, -1 / 3, attack=1)
    message = to_message(action, uses_cursor(screen()))
    assert (message.mouse_x, message.attack) == (3, True)
    assert message.mouse_y == pytest.approx(-1 / 3)
    assert to_message(action, uses_cursor(pb.Observation())).mouse_x == 20


def test_cursor_steps_are_symmetric():
    assert len(CURSOR_STEPS) == len(TURNS)
    assert tuple(-step for step in reversed(CURSOR_STEPS)) == CURSOR_STEPS


def test_slots_are_measured_from_the_cursor():
    seen = encode(screen(3, cursor_x=0.5, cursor_y=-1, hovered_slot=2))
    facts = dict(zip(SLOT_FACTS, seen["slot"][:, :3].tolist(), strict=True))
    assert facts["from_cursor_x"] == [-1.5, -0.5, 0.5]
    assert facts["from_cursor_y"] == [1, 1, 1]
    assert facts["hovered"] == [0, 0, 1]
    assert seen["slot_type"][:4].tolist() == [1, 2, 3, 0]
    assert seen["carried_type"][0] == 7 and seen["cursor"].tolist() == [0.5, -1, 0.5, 1]
    assert not seen["slot"][:, 3:].any()


def test_nothing_is_seen_of_slots_without_a_screen():
    seen = encode(FakeGame().reset().observation)
    assert not any(seen[key].any() for key in ("slot", "slot_type", "carried_type", "cursor"))
