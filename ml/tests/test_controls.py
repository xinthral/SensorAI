import numpy as np

from sensorai.controls import TURNS, nearest_turn, ray_angles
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
