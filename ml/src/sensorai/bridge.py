"""Talks to the Minecraft mod: one request, one reply."""

import socket
import struct
import time

from sensorai.v0 import sensorai_pb2 as pb

DEFAULT_PORT = 5555
_LENGTH = struct.Struct("<I")


class BridgeError(Exception):
    """The mod refused a request or the connection was lost."""


class Bridge:
    """A connection to one running game. Close it, or use it in a `with` block."""

    def __init__(
        self,
        port: int = DEFAULT_PORT,
        connect_timeout: float = 30.0,
        reply_timeout: float = 120.0,
    ):
        """Keeps trying for `connect_timeout` seconds, so the game may still be starting."""
        self._socket = _connect(port, connect_timeout)
        try:
            self._socket.settimeout(reply_timeout)
            self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            hello = pb.Hello(schema_version=pb.SCHEMA_VERSION_CURRENT)
            self.game: pb.HelloReply = self._ask(pb.AgentMessage(hello=hello), "hello")
        except BaseException:
            self.close()
            raise

    def reset(self, request: pb.ResetRequest | None = None) -> pb.ResetReply:
        """Starts an episode. Waits for the world to finish loading if needed."""
        self.send_reset(request or pb.ResetRequest(kind=pb.ResetRequest.KIND_SOFT))
        return self.receive_reset()

    def send_reset(self, request: pb.ResetRequest) -> None:
        """First half of `reset`, so several games can work at the same time."""
        self._send(pb.AgentMessage(reset=request))

    def receive_reset(self) -> pb.ResetReply:
        return self._receive("reset")

    def step(self, action: pb.Action) -> pb.StepReply:
        """Holds `action` for one step. After `dead`, reset before stepping again."""
        self.send_step(action)
        return self.receive_step()

    def send_step(self, action: pb.Action) -> None:
        """First half of `step`, so several games can work at the same time."""
        self._send(pb.AgentMessage(step=action))

    def receive_step(self) -> pb.StepReply:
        return self._receive("step")

    def set_reply_timeout(self, seconds: float) -> None:
        self._socket.settimeout(seconds)

    def close(self) -> None:
        self._socket.close()

    def __enter__(self) -> "Bridge":
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def _ask(self, message: pb.AgentMessage, expected: str):
        self._send(message)
        return self._receive(expected)

    def _send(self, message: pb.AgentMessage) -> None:
        body = message.SerializeToString()
        try:
            self._socket.sendall(_LENGTH.pack(len(body)) + body)
        except OSError as e:
            self.close()
            raise BridgeError(f"lost the connection to the game: {e}") from e

    def _receive(self, expected: str):
        try:
            (length,) = _LENGTH.unpack(self._read(_LENGTH.size))
            reply = pb.ModMessage.FromString(self._read(length))
        except OSError as e:
            self.close()  # a late reply would be mistaken for the next one
            raise BridgeError(f"lost the connection to the game: {e}") from e
        kind = reply.WhichOneof("body")
        if kind == "error":
            raise BridgeError(reply.error.message)
        if kind != expected:
            raise BridgeError(f"expected a {expected} reply, got {kind}")
        return getattr(reply, kind)

    def _read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            chunk = self._socket.recv(size - len(data))
            if not chunk:
                raise ConnectionError("the game closed the connection")
            data += chunk
        return bytes(data)


def _connect(port: int, timeout: float) -> socket.socket:
    deadline = time.monotonic() + timeout
    while True:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=2)
        except OSError as e:
            if time.monotonic() > deadline:
                raise BridgeError(f"no game is listening on port {port}") from e
            time.sleep(0.25)
