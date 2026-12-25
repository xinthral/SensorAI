"""Plays a saved agent live in the game, at normal speed.

  uv run python -m sensorai.watch my-run [--lesson c1_chop_tree] [--seed 1000000] [--dots]

Uses the run's best checkpoint unless you name another. Seeds from 1,000,000 are those of the
separate tests. In the game window, F8 shows what the agent sees and F9 changes the speed.
"""

import argparse

import numpy as np
import torch

from sensorai import lessons
from sensorai.environment import Assignment, SensorAIVectorEnv
from sensorai.evaluation import HELD_OUT
from sensorai.games import Game, export_launch
from sensorai.train import WORLD_SEED
from sensorai.training import RUNS, load_agent

PORT = 5569


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run", help="name of the run in ml/runs")
    parser.add_argument("--checkpoint", help="such as test_250000; default: best, else the newest")
    parser.add_argument("--lesson", help="default: the one it was learning")
    parser.add_argument("--seed", type=int, default=HELD_OUT)
    parser.add_argument("--episodes", type=int, default=5, help="each with the next seed")
    parser.add_argument("--dots", action="store_true", help="show what the agent sees")
    parser.add_argument("--fast", action="store_true", help="as fast as the game runs")
    options = parser.parse_args()

    folder = RUNS / options.run / "checkpoints"
    path = folder / f"{options.checkpoint or 'best'}.pt"
    if not options.checkpoint and not path.exists():
        path = max(folder.glob("step_*.pt"), default=path)
    if not path.exists():
        parser.error(f"there is no {path}")

    export_launch()
    watch = "FAST" if options.fast else "REAL_TIME"
    properties = {"testWorld": WORLD_SEED, "watch": watch, "overlay": options.dots}
    window = Game("watch", PORT, properties, size=(1280, 720), low_video=False)
    with window as game, game.connect() as bridge:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        agent, state = load_agent(path, bridge.game, device)
        lesson = lessons.load(options.lesson or state["curriculum"]["stage"])
        print(f"{path.stem} after {state['decisions']:,} decisions, playing {lesson.name}")
        seeds = iter(range(options.seed, options.seed + options.episodes + 1))
        env = SensorAIVectorEnv([bridge], lambda _: Assignment(lesson, next(seeds)))
        observed, infos = env.reset()
        started, played = np.ones(1, bool), 0
        while played < options.episodes:
            actions = agent.act(observed, infos["action_mask"], started, env.seeds)
            observed, _, terminated, truncated, infos = env.step(actions)
            started = terminated | truncated
            if started[0]:
                played += 1
                episode = infos["final_info"][0]["episode"]
                ending = "success" if episode["success"] else episode["death"] or "out of time"
                print(
                    f"seed {episode['seed']}: {ending} after {episode['decisions']} decisions, "
                    f"reward {episode['reward']:.2f}",
                    flush=True,
                )


if __name__ == "__main__":
    main()
