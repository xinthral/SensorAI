"""Sprint 6 budget test.

Usage:
  uv run python scripts/sprint6_budget.py practice               both practice tests, 3 seeds each
  uv run python scripts/sprint6_budget.py trial [--minutes 30]   trains C0 in four real games

The trial opens real games and closes them afterwards. Its run stays in ml/runs.
"""

import argparse
import json
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import torch
from budget_common import progress, report

from sensorai.games import export_launch
from sensorai.network import MAX_PARAMETERS
from sensorai.train import open_games
from sensorai.training import RUNS, Config, Trainer, load_agent

SEEDS = (0, 1, 2)
GB = 1024**3


def practice() -> int:
    results = {}
    for task in ("cartpole", "trees"):  # seeds side by side, tasks in turn
        progress(f"{task}, {len(SEEDS)} seeds side by side")
        script = Path(__file__).with_name("practice.py")
        runs = [
            subprocess.Popen(
                [sys.executable, str(script), task, "--seed", str(seed)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            for seed in SEEDS
        ]
        for seed, run in zip(SEEDS, runs, strict=True):
            lines = run.communicate()[0].strip().splitlines()
            results[f"1 {task} seed {seed}"] = (run.returncode == 0, lines[-1])
            progress(lines[-1])
    return report(results)


def gpu_memory_gb() -> float:
    """In use by all programs together."""
    query = ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]
    return int(subprocess.run(query, capture_output=True, text=True, check=True).stdout) / 1024


def trial(count: int, minutes: float) -> int:
    folder = RUNS / f"trial-{time.strftime('%Y%m%d-%H%M%S')}"
    with ExitStack() as stack:
        progress(f"opening {count} games")
        bridges = open_games(stack, count)
        trainer = Trainer(bridges, folder, Config())
        trainer.step()  # let Java and the graphics card warm up
        progress(f"training for {minutes:g} minutes; logs in {folder}")
        began, before = time.perf_counter(), trainer.decisions
        tests, said = 0, began
        whole_card = 0.0
        while time.perf_counter() - began < 60 * minutes:
            health = trainer.step()
            whole_card = max(whole_card, gpu_memory_gb())
            tests = len(trainer.scores)
            if time.perf_counter() - said >= 120:
                said = time.perf_counter()
                recent = [e for e in trainer._episodes if e["lesson"] == "c0_find_tree"]
                rate = sum(e["success"] for e in recent) / max(1, len(recent))
                progress(
                    f"{trainer.decisions:,} decisions, {health['decisions_per_second']:.0f}/s, "
                    f"C0 {rate:.0%} of the last {len(recent)}, entropy {health['entropy']:.2f}"
                )
        elapsed = time.perf_counter() - began
        speed = (trainer.decisions - before) / elapsed
        trainer.save()
        trainer.log.flush()
        finite = all(p.isfinite().all() for p in trainer.learner.network.parameters())
        load_agent(trainer.latest(), bridges[0].game, "cpu")
        saved = sorted(p.stem for p in (folder / "checkpoints").iterdir())
        logged = sum(1 for _ in (folder / "episodes.jsonl").open(encoding="utf-8"))
        logs = list(folder.glob("events.out.tfevents*"))
        own = torch.cuda.max_memory_reserved() / GB
        parameters = json.loads((folder / "config.json").read_text())["parameters"]
        scores = ", ".join(f"{s.lesson} {s.success:.0%} at {n:,}" for n, s in trainer.scores)
    return report(
        {
            "2 Fits": (
                parameters <= MAX_PARAMETERS and own <= 8,
                f"{parameters:,} parameters; training used {own:.2f} GB of graphics memory, "
                f"all programs together {whole_card:.2f} GB",
            ),
            "3 Speed": (
                speed >= 100,
                f"{speed:.0f} decisions/s from {count} games, including learning and "
                f"{tests} separate tests",
            ),
            "4 Trial": (
                bool(finite and saved and logged and logs),
                f"{elapsed / 60:.0f} minutes, {trainer.decisions:,} decisions, {logged} episodes; "
                f"checkpoints: {', '.join(saved)}; tests: {scores or 'none due'}",
            ),
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["practice", "trial"])
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--minutes", type=float, default=30)
    options = parser.parse_args()
    if options.mode == "practice":
        sys.exit(practice())
    progress("building")
    export_launch()
    sys.exit(trial(options.games, options.minutes))
