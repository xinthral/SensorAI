"""The agent's camera controls and where its vision rays point."""

import numpy as np

from sensorai.v0 import sensorai_pb2 as pb

# Degrees per decision; the same choices for left/right and up/down.
TURNS = (-45, -20, -8, -3, -1, 0, 1, 3, 8, 20, 45)


def nearest_turn(degrees: float) -> int:
    """The available turn closest to the wanted one."""
    return min(TURNS, key=lambda turn: abs(turn - degrees))


def ray_angles(game: pb.HelloReply) -> tuple[np.ndarray, np.ndarray]:
    """How far to turn right and down to aim at each ray, in degrees; shape (height, width).

    Exact while looking level, approximate when looking steeply up or down.
    """
    right, up = np.meshgrid(game.vision_columns, game.vision_rows)
    yaw = np.degrees(np.arctan(right))
    pitch = -np.degrees(np.arctan(up / np.hypot(1, right)))
    return yaw, pitch
