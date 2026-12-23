"""Draws a training run's progress as a picture. Safe to use while the run is going.

Usage: uv run --with matplotlib python scripts/plot_run.py g2-run1 [more runs...]
Each picture is saved as progress.png in the run's folder.
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from sensorai import lessons

RUNS = Path(__file__).resolve().parents[1] / "runs"
INK, SOFT, GRID, PAPER = "#191919", "#666666", "#e6e6e6", "#ffffff"
FEWEST = 20
LOOKS = {  # lesson: name, colour, episodes per average
    "c0_find_tree": ("Walk to a tree", "#257de0", 100),
    "c1_chop_tree": ("Chop a tree", "#f47230", 50),
}


def rolling(values: np.ndarray, size: int) -> np.ndarray:
    """Average over the last `size` episodes, or as many as there are so far."""
    sums = np.cumsum(np.insert(values.astype(float), 0, 0))
    ends = np.arange(1, len(values) + 1)
    begins = np.maximum(0, ends - size)
    return (sums[ends] - sums[begins]) / (ends - begins)


def line(axis, x, y, colour: str, label: str, ending: bool = True) -> None:
    # One point per learning round, once there are enough episodes for an average.
    keep = np.append(x[1:] != x[:-1], True) & (np.arange(len(x)) >= FEWEST - 1)
    x, y = x[keep], y[keep]
    axis.plot(x, y, color=colour, linewidth=2, solid_capstyle="round", label=label)
    if not ending:
        return
    axis.plot(x[-1], y[-1], "o", ms=8, color=colour, mec=PAPER, mew=2, clip_on=False, zorder=5)
    axis.annotate(
        f"{y[-1]:.0%}", (x[-1], y[-1]), (8, 0), textcoords="offset points", va="center", color=INK
    )


def limit(axis, y: float, text: str) -> None:
    axis.axhline(y, color=SOFT, linewidth=1.5, dashes=(4, 2.7), zorder=1)
    axis.text(
        0.3, y - 0.02, text, ha="left", va="top", color=SOFT, fontsize=9,
        transform=axis.get_yaxis_transform(),
    )  # fmt: skip


def draw(name: str) -> str:
    folder = RUNS / name
    with (folder / "episodes.jsonl").open(encoding="utf-8") as file:
        episodes = [json.loads(text) for text in file if text.endswith("\n")]
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK})
    figure, axes = plt.subplots(2, 1, figsize=(9, 7.5), sharex=True, facecolor=PAPER)
    chop = lessons.load("c1_chop_tree")
    for lesson, (title, colour, size) in LOOKS.items():
        own = [e for e in episodes if e["lesson"] == lesson]
        if len(own) < FEWEST:
            continue
        x = np.array([e["decisions_so_far"] for e in own])
        won = rolling(np.array([e["success"] for e in own]), size)
        line(axes[0], x, won, colour, f"{title}: now {won[-1]:.0%}", False)
        if lesson == chop.name:
            # The mining hint pays for the furthest progress in each life. It fades once half
            # of the episodes succeed, and then no longer shows how far the agent got, so the
            # line ends there.
            enough = (won >= 0.5) & (np.arange(len(own)) >= FEWEST - 1)
            end = int(np.argmax(enough)) if enough.any() else len(own)
            mined = np.array([e["reward_parts"].get("mining", 0) for e in own])
            mined /= chop.rewards.hints.mining
            line(axes[1], x[:end], rolling(mined, size)[:end], colour, title, end == len(own))
            if end < len(own):
                axes[1].text(
                    x[end], 0.5, "  Not measured from here:\n  the mining hint fades out",
                    color=SOFT, fontsize=9, va="center",
                )  # fmt: skip
    limit(axes[0], chop.gate, f"Needed to pass chopping: {chop.gate:.0%}")
    axes[0].legend(frameon=False, loc="lower right", labelcolor=INK, ncols=2, bbox_to_anchor=(1, 1))
    axes[0].set_title("How often it succeeds, in training", loc="left", fontweight="bold")
    axes[1].set_title("How far it gets into its best log, per life", loc="left", fontweight="bold")
    for axis in axes:
        axis.set_ylim(0, 1.04)
        axis.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:.0%}"))
        axis.grid(axis="y", color=GRID, linewidth=1)
        axis.set_axisbelow(True)
        axis.tick_params(colors=SOFT, length=0)
        axis.spines[:].set_visible(False)
        axis.set_facecolor(PAPER)
    axes[1].xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x / 1000:,.0f}K"))
    axes[1].set_xlabel("Decisions trained", color=SOFT)
    last = episodes[-1]
    figure.suptitle(
        f"{name}: {last['decisions_so_far']:,} decisions, {last['hours_so_far']:.1f} hours",
        x=0.01, ha="left", fontsize=13, fontweight="bold",
    )  # fmt: skip
    figure.text(
        0.01, 0.008, "Averages over the last 100 walking or 50 chopping episodes.",
        color=SOFT, fontsize=9,
    )  # fmt: skip
    figure.tight_layout(rect=(0, 0.025, 0.98, 1))
    path = folder / "progress.png"
    figure.savefig(path, dpi=130)
    return str(path)


if __name__ == "__main__":
    for run in sys.argv[1:]:
        print(draw(run))
