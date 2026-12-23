"""Converts the packed arrays in messages to and from NumPy."""

from typing import NamedTuple

import numpy as np

from sensorai.v0 import sensorai_pb2 as pb

UINT16 = np.dtype("<u2")
FLOAT32 = np.dtype("<f4")
UINT8 = np.dtype("u1")


class VisionArrays(NamedTuple):
    """Each array has shape (height, width). Arrays from `unpack_vision` are read-only."""

    type_id: np.ndarray
    distance: np.ndarray
    light: np.ndarray
    back_type_id: np.ndarray
    back_distance: np.ndarray


class SlotArrays(NamedTuple):
    """Each array has one entry per slot. Arrays from `unpack_slots` are read-only."""

    item_id: np.ndarray
    count: np.ndarray
    durability: np.ndarray


def unpack_vision(vision: pb.Vision) -> VisionArrays:
    shape = (vision.height, vision.width)
    return VisionArrays(
        np.frombuffer(vision.type_id, UINT16).reshape(shape),
        np.frombuffer(vision.distance, FLOAT32).reshape(shape),
        np.frombuffer(vision.light, UINT8).reshape(shape),
        np.frombuffer(vision.back_type_id, UINT16).reshape(shape),
        np.frombuffer(vision.back_distance, FLOAT32).reshape(shape),
    )


def pack_vision(arrays: VisionArrays) -> pb.Vision:
    height, width = arrays.type_id.shape
    return pb.Vision(
        width=width,
        height=height,
        type_id=arrays.type_id.astype(UINT16).tobytes(),
        distance=arrays.distance.astype(FLOAT32).tobytes(),
        light=arrays.light.astype(UINT8).tobytes(),
        back_type_id=arrays.back_type_id.astype(UINT16).tobytes(),
        back_distance=arrays.back_distance.astype(FLOAT32).tobytes(),
    )


def unpack_slots(slots: pb.Slots) -> SlotArrays:
    arrays = SlotArrays(
        np.frombuffer(slots.item_id, UINT16),
        np.frombuffer(slots.count, UINT8),
        np.frombuffer(slots.durability, FLOAT32),
    )
    if len({len(a) for a in arrays}) != 1:
        raise ValueError(f"slot arrays differ in length: {[len(a) for a in arrays]}")
    return arrays


def pack_slots(arrays: SlotArrays) -> pb.Slots:
    return pb.Slots(
        item_id=arrays.item_id.astype(UINT16).tobytes(),
        count=arrays.count.astype(UINT8).tobytes(),
        durability=arrays.durability.astype(FLOAT32).tobytes(),
    )
