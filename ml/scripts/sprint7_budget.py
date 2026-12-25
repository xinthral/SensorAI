"""Sprint 7 budget test. Opens real games and closes them afterwards.

Usage:
  uv run python scripts/sprint7_budget.py worlds                 20 new worlds in a row, about 5 min
  uv run python scripts/sprint7_budget.py run NAME --seed 1      one training run for gate G2
  uv run python scripts/sprint7_budget.py scores NAME [NAME...]  races, and scores in the wild

Ask the owner before `run`: it keeps the PC busy for up to several hours. Run it again with the
same name to continue. Results go to ml/runs/NAME/result.json and ml/wild_scores.json.
"""

import argparse
import json
import statistics
import sys
import time
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path

import torch
from budget_common import progress, report
from sprint3_budget import memory_gb

from sensorai import lessons
from sensorai.agents import Lumberjack, RandomAgent, StickyRandomAgent
from sensorai.evaluation import Score, evaluate, held_out_seeds, race
from sensorai.games import Game, export_launch
from sensorai.train import WORLD_SEED, open_games
from sensorai.training import RUNS, Config, Trainer, load_agent
from sensorai.v0 import sensorai_pb2 as pb

WORLDS_PORT = 5567
WORLDS = 20
LIMIT = 5_000_000
PATIENCE = 1_000_000
PROGRESS = 0.05  # a rise in training success that counts as progress
C0, C1, WILD = "c0_find_tree", "c1_chop_tree", "natural_trees"
SECONDS = 0.2  # game time per decision
WILD_SCORES = Path(__file__).resolve().parents[1] / "wild_scores.json"


# ---- New worlds ----


def worlds() -> int:
    lesson = lessons.load(WILD)
    seconds, memory, views, soft, seeds = [], [], [], [], []
    with Game("worlds", WORLDS_PORT, {"testWorld": WORLD_SEED}) as game, game.connect() as bridge:
        for i in range(WORLDS):
            world = 0 if i in (0, WORLDS - 1) else i  # the first seed again at the end
            request = lesson.reset_request(world * lessons.LIVES_PER_WORLD)
            request.kind, request.world_seed = pb.ResetRequest.KIND_HARD, world
            started = time.perf_counter()
            reply = bridge.reset(request)
            seconds.append(time.perf_counter() - started)
            views.append((reply.telemetry.x, reply.telemetry.y, reply.telemetry.z))
            seeds.append(reply.telemetry.seed == world)
            for life in range(1, 4):  # a few lives at other spots
                started = time.perf_counter()
                bridge.reset(lesson.reset_request(world * lessons.LIVES_PER_WORLD + life))
                soft.append(time.perf_counter() - started)
                for _ in range(20):
                    bridge.step(pb.Action(move=1, attack=True, mouse_x=8))
            memory.append(memory_gb([game])[0])
            progress(f"world {i + 1}: {seconds[-1]:.1f} s, {memory[-1]:.2f} GB")
        saves = len(list((game.folder / "saves").iterdir()))
    half = len(memory) // 2
    middle, last = max(memory[half // 2 : half + half // 2]), max(memory[-(half // 2) :])
    return report(
        {
            "5 New worlds": (
                all(seeds) and max(memory) <= 4 and last <= middle * 1.1,
                f"{len(seconds)} in a row; {max(memory):.2f} GB at most, peak {middle:.2f} GB in "
                f"the middle half and {last:.2f} GB in the last quarter",
            ),
            "- Same seed, same start": (
                views[0] == views[-1],
                f"{views[0]} and {views[-1]}; {len(set(views))} different starts",
            ),
            "- Loading time (no limit)": (
                True,
                f"median {statistics.median(seconds):.1f} s, slowest {max(seconds):.1f} s; "
                f"next life in the same world: median {statistics.median(soft):.2f} s, "
                f"slowest {max(soft):.2f} s; {saves} saved worlds left in the folder",
            ),
        }
    )


# ---- Training ----


def run(name: str, seed: int, count: int) -> int:
    folder = RUNS / name
    config = None if (folder / "config.json").exists() else Config(seed=seed)
    with ExitStack() as stack:
        progress(f"opening {count} games")
        bridges = open_games(stack, count)
        trainer = Trainer(bridges, folder, config)
        progress(f"training; logs in {folder}")
        best, improved, said = 0.0, trainer.decisions, time.monotonic()
        stalled = False
        while not trainer.curriculum.finished and trainer.decisions < LIMIT and not stalled:
            health = trainer.step()
            rate, current = trainer.success_rate(), trainer.curriculum.current.name
            if current != C1:
                improved = trainer.decisions
            elif rate is not None and rate >= best + PROGRESS:
                best, improved = rate, trainer.decisions
            stalled = trainer.decisions - improved >= PATIENCE
            if time.monotonic() - said >= 300:
                said = time.monotonic()
                progress(
                    f"{trainer.decisions:,}, {trainer.hours:.2f} h, {current} "
                    f"{'-' if rate is None else format(rate, '.0%')}, "
                    f"{health['decisions_per_second']:.0f}/s, entropy {health['entropy']:.1f}"
                )
        trainer.save()
        trainer.log.flush()
        passed = trainer.curriculum.finished
        result = {
            "passed": passed,
            "stalled": stalled,
            "decisions": trainer.decisions,
            "hours": trainer.hours,
            "firsts": trainer.firsts,
        }
        results = {
            "1 First win": (
                passed,
                f"after {trainer.decisions:,} decisions, {trainer.hours:.2f} hours"
                + ("; stopped, no progress for 1 million decisions" if stalled else ""),
            )
        }
        if passed:
            agent, _ = load_agent(trainer.latest(), bridges[0].game, trainer.device)
            for lesson, gate in ((C1, 0.8), (C0, 0.9)):
                score = trainer.scores[-1][1] if lesson == C1 and trainer.scores else None
                score = score or evaluate(bridges, lessons.load(lesson), agent)
                result[lesson] = asdict(score)
                line = "1 Chops trees" if lesson == C1 else "2 Still walks to trees"
                results[line] = (score.success >= gate, describe(score))
        first = trainer.firsts.get(C1)
        results["4 First log ever"] = (
            True,
            f"after {first['decisions']:,} decisions, {first['hours']:.2f} h" if first else "none",
        )
        (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return report(results)


def describe(score: Score) -> str:
    if not score.fastest:
        return f"{score.success:.0%} of {score.episodes}"
    return (
        f"{score.success:.0%} of {score.episodes}; fastest {score.fastest * SECONDS:.1f} s, "
        f"median {score.decisions * SECONDS:.1f} s of game time; {score.deaths} deaths"
    )


# ---- Races and the wild ----


def scores(names: list[str], count: int, episodes: int) -> int:
    results, saved = {}, {}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    with ExitStack() as stack:
        progress(f"opening {count} games")
        bridges = open_games(stack, count)
        game = bridges[0].game
        agents = {
            "random": RandomAgent(0),
            "sticky_random": StickyRandomAgent(0),
            "lumberjack": Lumberjack(game),
        }
        for name in names:
            path = max((RUNS / name / "checkpoints").glob("step_*.pt"))
            agents[name] = load_agent(path, game, device)[0]
        for lesson in (C1, WILD):
            found = {}
            for name, agent in agents.items():
                started = time.perf_counter()
                seeds = held_out_seeds(episodes)
                found[name] = evaluate(bridges, lessons.load(lesson), agent, seeds)
                line = "3 In the wild" if lesson == WILD else "4 Flat area"
                results[f"{line}, {name}"] = (True, describe(found[name]))
                progress(
                    f"{lesson} {name}: {describe(found[name])} "
                    f"({time.perf_counter() - started:.0f} s)"
                )
            wins = race(found)
            results[f"4 Race, {lesson}"] = (True, json.dumps(wins))
            saved[lesson] = {"race": wins} | {n: asdict(s) for n, s in found.items()}
    if episodes == 100:
        WILD_SCORES.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8", newline="\n")
    return report(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["worlds", "run", "scores"])
    parser.add_argument("names", nargs="*", help="training runs in ml/runs")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--episodes", type=int, default=100)
    options = parser.parse_args()
    if options.mode == "run" and len(options.names) != 1:
        parser.error("name one run")
    progress("building")
    export_launch()
    if options.mode == "worlds":
        sys.exit(worlds())
    if options.mode == "run":
        sys.exit(run(options.names[0], options.seed, options.games))
    sys.exit(scores(options.names, options.games, options.episodes))
