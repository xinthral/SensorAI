import socket

import pytest

from sensorai.games import Game


def test_refuses_a_port_in_use():
    with socket.create_server(("127.0.0.1", 0)) as other:
        with pytest.raises(RuntimeError, match="is in use"):
            Game("unused", port=other.getsockname()[1])
