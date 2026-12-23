import socket
import struct
import threading

import pytest

from sensorai.bridge import Bridge, BridgeError
from sensorai.v0 import sensorai_pb2 as pb


class FakeGame:
    """Answers each request with the next prepared reply, sent a few bytes at a time."""

    def __init__(self, *replies: pb.ModMessage):
        self.received: list[pb.AgentMessage] = []
        self._replies = replies
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port = self._listener.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        connection, _ = self._listener.accept()
        with connection, connection.makefile("rb") as stream:
            for reply in self._replies:
                (length,) = struct.unpack("<I", stream.read(4))
                self.received.append(pb.AgentMessage.FromString(stream.read(length)))
                body = reply.SerializeToString()
                frame = struct.pack("<I", len(body)) + body
                for start in range(0, len(frame), 3):
                    connection.sendall(frame[start : start + 3])


HELLO = pb.ModMessage(hello=pb.HelloReply(minecraft_version="26.4.1"))


def test_hello_reset_and_step():
    step = pb.StepReply(dead=True, game_nanos=5)
    game = FakeGame(HELLO, pb.ModMessage(reset=pb.ResetReply()), pb.ModMessage(step=step))
    with Bridge(game.port) as bridge:
        assert bridge.game.minecraft_version == "26.4.1"
        bridge.reset()
        assert bridge.step(pb.Action(jump=True)) == step
    assert game.received[0].hello.schema_version == pb.SCHEMA_VERSION_CURRENT
    assert game.received[2].step.jump


def test_errors_from_the_game_are_raised():
    refusal = pb.ModMessage(error=pb.Error(message="Reset before stepping"))
    game = FakeGame(HELLO, refusal)
    with Bridge(game.port) as bridge, pytest.raises(BridgeError, match="Reset before stepping"):
        bridge.step(pb.Action())


def test_lost_connection_is_reported():
    game = FakeGame(HELLO)
    with Bridge(game.port) as bridge, pytest.raises(BridgeError, match="lost the connection"):
        bridge.reset()


def test_no_game_running():
    with socket.create_server(("127.0.0.1", 0)) as unused:
        port = unused.getsockname()[1]
    with pytest.raises(BridgeError, match="no game is listening"):
        Bridge(port, connect_timeout=0)
