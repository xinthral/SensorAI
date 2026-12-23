import runpy
from pathlib import Path

import numpy as np
import pytest

from sensorai import arrays
from sensorai.v0 import sensorai_pb2 as pb

ML = Path(__file__).resolve().parent.parent


def test_generated_code_is_current(tmp_path):
    generate = runpy.run_path(str(ML / "scripts" / "generate_proto.py"))["generate"]
    generate(tmp_path)
    for name in ("sensorai_pb2.py", "sensorai_pb2.pyi"):
        committed = (ML / "src" / "sensorai" / "v0" / name).read_text()
        fresh = (tmp_path / "sensorai" / "v0" / name).read_text()
        assert committed == fresh, "run: uv run python scripts/generate_proto.py"


def test_vision_survives_packing():
    shape = (18, 32)
    before = arrays.VisionArrays(
        np.arange(576).reshape(shape) + 60000,
        np.linspace(0, 64, 576, dtype=np.float32).reshape(shape),
        np.arange(576).reshape(shape) % 16,
        np.arange(576).reshape(shape) + 1,
        np.linspace(1, 128, 576, dtype=np.float32).reshape(shape),
    )
    after = arrays.unpack_vision(arrays.pack_vision(before))
    for old, new in zip(before, after, strict=True):
        np.testing.assert_array_equal(old, new)


def test_mismatched_slots_are_rejected():
    with pytest.raises(ValueError, match="differ in length"):
        arrays.unpack_slots(pb.Slots(item_id=b"\0\0", count=b"\0\0", durability=b"\0\0\0\0"))


def test_observation_has_no_reward_only_data():
    """The policy must never be able to reach events or telemetry."""
    seen, queue = set(), [pb.Observation.DESCRIPTOR]
    while queue:
        message = queue.pop()
        if message.name not in seen:
            seen.add(message.name)
            queue += [f.message_type for f in message.fields if f.message_type]
    assert seen.isdisjoint(
        {
            "Event",
            "Telemetry",
            *(f.message_type.name for f in pb.Event.DESCRIPTOR.fields if f.message_type),
        }
    )
