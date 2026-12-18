import json
import math
import statistics
from contextlib import contextmanager
from pathlib import Path

from grader import score_rollout
from harness import run_rollout


# ---------- statistics ----------

def wilson_interval(successes, n, z=1.96):
    """95% confidence interval for a success rate (Wilson score interval).
    With small samples, a measured rate is uncertain: 10/20 is consistent with a true
    rate anywhere from about 30% to 70%. Unlike the simple +/- formula, this stays
    within [0, 1] and is sensible even at 0/n or n/n."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denominator = 1 + z ** 2 / n
    center = (p + z ** 2 / (2 * n)) / denominator
    half_width = z * math.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / denominator
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def summarize_task(scores, patches):
    """Summary for one task: solve rate with its interval, mean rewards, and a
    compact record of every rollout (kept for failure analysis)."""
    n = len(scores)
    solved = int(sum(s["reward_binary"] for s in scores))
    low, high = wilson_interval(solved, n)
    return {
        "solved": solved,
        "n": n,
        "solve_rate": solved / n,
        "ci95": [low, high],
        "mean_fraction": statistics.fmean(s["reward_fraction"] for s in scores),
        "mean_leaky": statistics.fmean(s["reward_leaky"] for s in scores),
        "rollouts": [
            {
                "binary": s["reward_binary"],
                "fraction": s["reward_fraction"],
                "leaky": s["reward_leaky"],
                "f2p_passed": s["f2p_passed"],
                "p2p_passed": s["p2p_passed"],
                "timed_out": s["timed_out"],
                "patch": patch,
                "test_output": s["output"],
            }
            for s, patch in zip(scores, patches)
        ],
    }


# ---------- loading and switching the adapter ----------

def load_trained(qwen, run_dir):
    """Attach the trained LoRA adapter from a run's checkpoint (for evaluation only)."""
    from peft import PeftModel

    if isinstance(qwen.model, PeftModel):
        raise RuntimeError(
            "This model already has a LoRA adapter. Restart the session and load "
            "a fresh QwenModel before loading a trained one."
        )
    qwen.model = PeftModel.from_pretrained(qwen.model, Path(run_dir) / "checkpoint" / "adapter")
    qwen.model.eval()
    print(f"loaded trained adapter from {run_dir}")


@contextmanager
def adapter_disabled(qwen):
    """Inside this block the model behaves exactly like the base model (the LoRA
    adapter is switched off), so base and trained can be compared with one loaded model."""
    from peft import PeftModel

    if isinstance(qwen.model, PeftModel):
        with qwen.model.disable_adapter():
            yield
    else:
        yield   # no adapter attached: it already is the base model


# ---------- evaluation ----------

def evaluate(qwen, tasks, n_per_task=20, label="", seed=0):
    """Run n_per_task rollouts on each task and score them.
    The overall solve rate averages the tasks equally, so a task doesn't count
    more just because it happens to be in the list once."""
    import torch

    torch.manual_seed(seed)   # same seed for every condition, so comparisons are reproducible
    results = {"label": label, "n_per_task": n_per_task, "seed": seed, "tasks": {}}

    for task in tasks:
        scores, patches = [], []
        for _ in range(n_per_task):
            rollout = run_rollout(task, qwen)
            scores.append(score_rollout(task, rollout))
            patches.append(rollout["patch"])
        summary = summarize_task(scores, patches)
        results["tasks"][str(task)] = summary
        low, high = summary["ci95"]
        print(f"[{label}] {task}: {summary['solved']}/{summary['n']} solved "
              f"({summary['solve_rate']:.0%}, 95% CI {low:.0%}-{high:.0%})")

    task_rates = [t["solve_rate"] for t in results["tasks"].values()]
    results["overall_solve_rate"] = statistics.fmean(task_rates)
    results["total_solved"] = sum(t["solved"] for t in results["tasks"].values())
    results["total_n"] = sum(t["n"] for t in results["tasks"].values())
    print(f"[{label}] overall: {results['overall_solve_rate']:.0%} "
          f"({results['total_solved']}/{results['total_n']})")
    return results


def save_results(path, results):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(results, indent=2))


def load_results(path):
    return json.loads(Path(path).read_text())


def compare(base, trained):
    """Print base vs trained side by side for every task."""
    print(f"{'task':<40} {'base':>22} {'trained':>22}")
    for task in base["tasks"]:
        b, t = base["tasks"][task], trained["tasks"][task]
        b_text = f"{b['solved']}/{b['n']} ({b['ci95'][0]:.0%}-{b['ci95'][1]:.0%})"
        t_text = f"{t['solved']}/{t['n']} ({t['ci95'][0]:.0%}-{t['ci95'][1]:.0%})"
        print(f"{Path(task).name:<40} {b_text:>22} {t_text:>22}")
    print(f"{'overall':<40} {base['overall_solve_rate']:>22.0%} {trained['overall_solve_rate']:>22.0%}")