import socket

import pytest

from sensorai.games import Game, set_options


def test_refuses_a_port_in_use():
    with socket.create_server(("127.0.0.1", 0)) as other:
        with pytest.raises(RuntimeError, match="is in use"):
            Game("unused", port=other.getsockname()[1])


def test_changes_only_the_named_options(tmp_path):
    path = tmp_path / "options.txt"
    path.write_text("version:5141\nrenderDistance:12\nlang:en_us\n")
    for _ in range(2):  # doing it again changes nothing
        set_options(path, {"renderDistance": "8"})
    assert sorted(path.read_text().splitlines()) == [
        "lang:en_us",
        "renderDistance:8",
        "version:5141",
    ]
