"""Trains the agent in real games. Run it again with the same name to continue.

  uv run python -m sensorai.train my-run [--games 4] [--minutes 30]

Watch progress with: uv run tensorboard --logdir runs
Stop with Ctrl+C; it saves first.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

from sensorai.games import Game, export_launch
from sensorai.training import RUNS, Config, Trainer

FIRST_PORT = 5571
WORLD_SEED = 12345


def open_games(stack: ExitStack, count: int) -> list:
    """Opens flat worlds for lessons and returns a connection to each."""
    games = [
        stack.enter_context(Game(f"train{i}", FIRST_PORT + i, {"testWorld": WORLD_SEED}))
        for i in range(count)
    ]
    # Load everything first: a game left waiting mid-episode drops its agent.
    with ThreadPoolExecutor(count) as pool:
        list(pool.map(lambda game: game.wait_for_log("joined the game"), games))
    return [stack.enter_context(game.connect()) for game in games]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("name", help="names the run and its folder in ml/runs")
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--minutes", type=float, help="stop after this long")
    parser.add_argument("--decisions", type=int, help="stop after this many in total")
    parser.add_argument("--seed", type=int, default=0, help="only for a new run")
    options = parser.parse_args()
    folder = RUNS / options.name
    config = None if (folder / "config.json").exists() else Config(seed=options.seed)
    print("building and opening the games", flush=True)
    export_launch()
    with ExitStack() as stack:
        trainer = Trainer(open_games(stack, options.games), folder, config)
        print(f"training; logs in {folder}", flush=True)
        minutes = options.minutes
        trainer.run(options.decisions, None if minutes is None else 60 * minutes)
        print(f"saved after {trainer.decisions:,} decisions", flush=True)


if __name__ == "__main__":
    main()
