"""A scripted agent that chops a tree, to prove the senses and controls are enough for it.

It uses only what the policy will get: observations in, actions with the 11 turns out.
"""

import numpy as np

from sensorai.arrays import unpack_slots, unpack_vision
from sensorai.bridge import Bridge
from sensorai.controls import nearest_turn, ray_angles
from sensorai.v0 import sensorai_pb2 as pb

LOG = "minecraft:oak_log"
MAX_STEPS = 400


class Lumberjack:
    def __init__(self, bridge: Bridge):
        self.bridge = bridge
        types = list(bridge.game.vision_types)
        self.log = types.index(LOG)
        self.leaves = types.index("minecraft:oak_leaves")
        self.drop = types.index("entity:minecraft:item")
        self.log_item = list(bridge.game.item_types).index(LOG)
        self.yaw, self.pitch = ray_angles(bridge.game)

    def chop_and_collect(self, observation: pb.Observation) -> int | None:
        """Steps until a log is in the inventory, or None if it takes too long."""
        for step in range(MAX_STEPS):
            if self.has_log(observation):
                return step
            reply = self.bridge.step(self.choose(observation))
            if reply.dead:
                return None
            observation = reply.observation
        return None

    def has_log(self, observation: pb.Observation) -> bool:
        return bool((unpack_slots(observation.inventory.slots).item_id == self.log_item).any())

    def choose(self, observation: pb.Observation) -> pb.Action:
        crosshair = observation.crosshair
        if crosshair.in_reach and crosshair.type_id == self.log:
            return pb.Action(attack=True)  # stand still and keep hitting
        if crosshair.in_reach and crosshair.type_id == self.leaves:
            return pb.Action(attack=True)  # leaves in the way
        vision = unpack_vision(observation.vision)
        target = self.nearest(vision, self.drop)
        if target is None:
            target = self.nearest(vision, self.log)
        if target is None:
            level = nearest_turn(-observation.body.pitch)
            return pb.Action(mouse_x=20, mouse_y=level)  # look around
        yaw, pitch, distance = target
        stuck = observation.body.velocity_forward < 0.02
        facing = abs(yaw) < 20
        return pb.Action(
            mouse_x=nearest_turn(yaw),
            mouse_y=nearest_turn(pitch),
            move=pb.Action.MOVE_FORWARD if facing and distance > 1 else pb.Action.MOVE_NONE,
            jump=facing and distance > 2 and stuck,
        )

    def nearest(self, vision, type_id: int) -> tuple[float, float, float] | None:
        """Turn and distance to the nearest ray that met this type, also behind leaves or grass."""
        front = np.where(vision.type_id == type_id, vision.distance, np.inf)
        back = np.where(vision.back_type_id == type_id, vision.back_distance, np.inf)
        distance = np.minimum(front, back)
        ray = np.unravel_index(np.argmin(distance), distance.shape)
        if not np.isfinite(distance[ray]):
            return None
        return float(self.yaw[ray]), float(self.pitch[ray]), float(distance[ray])
