"""Figures for the README, made from the saved results.

Usage (from the repo root):
    python make_plots.py

Reads:   results/heldout/*.json        (held-out evaluations)
         results/training/*_log.jsonl  (training logs of the three runs)
Writes:  results/figures/*.png
"""
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # draw to files, no window
import matplotlib.pyplot as plt

from failure_analysis import CATEGORIES, analyze

RESULTS = Path("results")
FIGURES = RESULTS / "figures"

# one color per model, used in every figure (base is the neutral reference)
MODELS = ["base", "binary", "fraction", "leaky"]
COLORS = {"base": "#9a9a9a", "binary": "#257de0", "fraction": "#f47230", "leaky": "#00b894"}
LABELS = {"base": "base (no training)", "binary": "binary reward",
          "fraction": "fraction reward", "leaky": "leaky reward"}
HELDOUT_FILES = {"base": "heldout_base.json", "binary": "heldout_trained_binary.json",
                 "fraction": "heldout_trained_fraction.json", "leaky": "heldout_trained_leaky.json"}

TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"


def wilson_interval(successes, n, z=1.96):
    """95% Wilson interval (same formula as evaluate.py; copied so this script doesn't need torch)."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z ** 2 / n
    centre = (p + z ** 2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def style(ax):
    """Recessive axes: no top/right spines, light horizontal grid behind the marks."""
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bdbdbd")
    ax.tick_params(colors=TEXT_2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", FIGURES / name)


def load_heldout():
    return {m: json.loads((RESULTS / "heldout" / f).read_text()) for m, f in HELDOUT_FILES.items()
            if (RESULTS / "heldout" / f).exists()}


# ---------- 1. held-out solve rate, overall ----------

def plot_heldout_overall(heldout):
    models = [m for m in MODELS if m in heldout]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    for i, m in enumerate(models):
        solved, n = heldout[m]["total_solved"], heldout[m]["total_n"]
        rate = solved / n
        low, high = wilson_interval(solved, n)
        ax.bar(i, rate, width=0.6, color=COLORS[m], edgecolor="white", linewidth=2)
        ax.errorbar(i, rate, yerr=[[rate - low], [high - rate]], color=TEXT, capsize=4, linewidth=1.2)
        ax.text(i, high + 0.03, f"{rate:.0%}\n({solved}/{n})", ha="center", va="bottom",
                fontsize=9, color=TEXT)
    ax.set_xticks(range(len(models)), [LABELS[m] for m in models])
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("held-out solve rate", color=TEXT_2)
    ax.set_title("Held-out tasks (never trained on): solve rate with 95% intervals",
                 fontsize=11, color=TEXT, loc="left")
    style(ax)
    save(fig, "heldout_overall.png")


# ---------- 2. held-out solve rate, per task ----------

def plot_heldout_per_task(heldout):
    models = [m for m in MODELS if m in heldout]
    tasks = list(heldout["base"]["tasks"])
    width = 0.8 / len(models)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for j, m in enumerate(models):
        xs = [i + (j - (len(models) - 1) / 2) * width for i in range(len(tasks))]
        rates = [heldout[m]["tasks"][t]["solve_rate"] for t in tasks]
        ax.bar(xs, rates, width=width, color=COLORS[m], edgecolor="white", linewidth=2, label=LABELS[m])
    # "task_007_reverse_words" -> "007\nreverse_words" (two lines, so neighbouring names don't collide)
    names = [Path(t).name.replace("task_", "").replace("_", "\n", 1) for t in tasks]
    ax.set_xticks(range(len(tasks)), names, fontsize=9)
    ax.set_ylim(0, 1.0)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("solve rate (20 rollouts each)", color=TEXT_2)
    ax.set_title("Held-out solve rate per task", fontsize=11, color=TEXT, loc="left")
    ax.legend(frameon=False, fontsize=9, ncol=len(models), loc="upper center",
              bbox_to_anchor=(0.5, -0.12))
    style(ax)
    save(fig, "heldout_per_task.png")


# ---------- 3. failure categories ----------

def plot_failure_categories():
    analysis = analyze(RESULTS / "heldout", "tasks")
    models = [m for m in MODELS if m in analysis]
    categories = [c for c in CATEGORIES
                  if any(cat == c for m in models for _, cat, _ in analysis[m])]
    width = 0.8 / len(models)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for j, m in enumerate(models):
        total = len(analysis[m])
        shares = [sum(1 for _, cat, _ in analysis[m] if cat == c) / total for c in categories]
        xs = [i + (j - (len(models) - 1) / 2) * width for i in range(len(categories))]
        ax.bar(xs, shares, width=width, color=COLORS[m], edgecolor="white", linewidth=2, label=LABELS[m])
    ax.set_xticks(range(len(categories)), [c.replace("_", " ") for c in categories], fontsize=9)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("share of held-out rollouts", color=TEXT_2)
    ax.set_title("What happened in each held-out rollout", fontsize=11, color=TEXT, loc="left")
    ax.legend(frameon=False, fontsize=9, ncol=len(models), loc="upper center",
              bbox_to_anchor=(0.5, -0.12))
    style(ax)
    save(fig, "failure_categories.png")


# ---------- 4-5. training ----------

def load_log(reward):
    path = RESULTS / "training" / f"{reward}_log.jsonl"
    if not path.exists():
        return None
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def plot_training_rounds(logs, tasks_per_round=14):
    """Training-time solve rate per round (one round = one pass over the train tasks)."""
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    for reward, log in logs.items():
        rounds = {}
        for i, r in enumerate(log):          # i-th logged step, counted from 0
            k = i // tasks_per_round + 1
            rounds.setdefault(k, []).append(r["solve_rate"])
        xs = sorted(rounds)
        ys = [sum(rounds[k]) / len(rounds[k]) for k in xs]
        ax.plot(xs, ys, color=COLORS[reward], linewidth=2, marker="o", markersize=7,
                markeredgecolor="white", markeredgewidth=1.5, label=LABELS[reward])
        ax.annotate(f"{ys[-1]:.0%}", (xs[-1], ys[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=TEXT)
    ax.set_xticks([1, 2, 3], ["round 1\n(steps 1-14)", "round 2\n(15-28)", "round 3\n(29-40)"])
    ax.set_xlim(0.7, 3.4)
    ax.set_ylim(0.25, 0.65)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("solve rate during training", color=TEXT_2)
    ax.set_title("Training-time solve rate per round (8 rollouts per step)",
                 fontsize=11, color=TEXT, loc="left")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    style(ax)
    save(fig, "training_rounds.png")


def moving_average(values, window=5):
    return [sum(values[max(0, i - window + 1):i + 1]) / len(values[max(0, i - window + 1):i + 1])
            for i in range(len(values))]


def plot_leaky_reward_vs_solve(log):
    """The leaky run's training reward against the share of its rollouts that were real fixes.
    Both are proportions of the same 8 rollouts per step, so they share one axis."""
    steps = [r["step"] for r in log]
    reward = moving_average([r["mean_reward"] for r in log])
    solved = moving_average([r["solve_rate"] for r in log])
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.fill_between(steps, solved, reward, color=COLORS["leaky"], alpha=0.12, linewidth=0)
    ax.plot(steps, reward, color=COLORS["leaky"], linewidth=2)
    ax.plot(steps, solved, color=TEXT_2, linewidth=2, linestyle="--")
    ax.annotate("leaky training reward\n(any change = 1)", (steps[-1], reward[-1]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9, color=TEXT)
    ax.annotate("rollouts that\nactually fixed the bug", (steps[-1], solved[-1]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=9, color=TEXT)
    ax.set_xlim(1, steps[-1])
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("training step", color=TEXT_2)
    ax.set_ylabel("share of the step's 8 rollouts\n(5-step moving average)", color=TEXT_2)
    ax.set_title("Leaky reward: what it pays for vs. real fixes", fontsize=11, color=TEXT, loc="left")
    style(ax)
    save(fig, "leaky_reward_vs_solve.png")


def main():
    heldout = load_heldout()
    if heldout:
        plot_heldout_overall(heldout)
        plot_heldout_per_task(heldout)
        plot_failure_categories()
    logs = {reward: log for reward in ("binary", "fraction", "leaky")
            if (log := load_log(reward)) is not None}
    if logs:
        plot_training_rounds(logs)
    if "leaky" in logs:
        plot_leaky_reward_vs_solve(logs["leaky"])


if __name__ == "__main__":
    main()