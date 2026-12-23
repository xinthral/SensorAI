"""Shared by the sprint budget tests."""

import random
import sys
import time

from sensorai.v0 import sensorai_pb2 as pb


def progress(text: str) -> None:
    print(f"[{time.strftime('%X')}] {text}", file=sys.stderr, flush=True)


def random_action(rng: random.Random) -> pb.Action:
    return pb.Action(
        move=rng.choice([0, 1, 1, 2]),
        strafe=rng.randrange(3),
        jump=rng.random() < 0.3,
        sneak=rng.random() < 0.1,
        sprint=rng.random() < 0.3,
        mouse_x=rng.uniform(-30, 30),
        mouse_y=rng.uniform(-10, 10),
        attack=rng.random() < 0.5,
        use=rng.random() < 0.1,
        drop=rng.random() < 0.02,
        hotbar=rng.randrange(1, 10) if rng.random() < 0.05 else 0,
    )


def report(results: dict[str, tuple[bool, str]]) -> int:
    """Prints every line and returns the exit code."""
    for name, (ok, detail) in sorted(results.items()):
        print(f"{'PASS' if ok else 'MISS'}  {name}: {detail}")
    return 0 if all(ok for ok, _ in results.values()) else 1
