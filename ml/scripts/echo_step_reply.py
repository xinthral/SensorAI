"""Python half of the Java round-trip test: rebuilds a StepReply from its decoded values.

Going through NumPy and plain Python values, rather than copying bytes, means a
field that Python doesn't know about is lost and the Java side notices.
"""

import sys
from pathlib import Path

from google.protobuf import json_format

from sensorai import arrays
from sensorai.v0 import sensorai_pb2 as pb


def rebuild(data: bytes) -> bytes:
    received = pb.StepReply.FromString(data)
    reply = json_format.ParseDict(json_format.MessageToDict(received), pb.StepReply())

    source, target = received.observation, reply.observation
    target.vision.CopyFrom(arrays.pack_vision(arrays.unpack_vision(source.vision)))
    for old, new in (
        (source.inventory.slots, target.inventory.slots),
        (source.gui.slots, target.gui.slots),
        (source.gui.carried, target.gui.carried),
    ):
        new.CopyFrom(arrays.pack_slots(arrays.unpack_slots(old)))
    return reply.SerializeToString()


if __name__ == "__main__":
    request, response = map(Path, sys.argv[1:])
    response.write_bytes(rebuild(request.read_bytes()))
