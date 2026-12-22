"""Failure analysis: sort every held-out rollout into an outcome category, and compare the
base model with each trained model.

Usage (from the repo root):
    python failure_analysis.py                  # reads results/heldout, writes the reports
    python failure_analysis.py results/heldout tasks

Writes:
    results/failure_analysis.md   tables of category counts (overall and per task)
    results/failure_examples.md   a few example rollouts per category, for reading by hand

Note: the evaluation results store each rollout's patch and test output, not its full
conversation. So "no_change" covers every way of ending with an unchanged file (the fix
written in a python block, a write rejected for a missing EOF, rewriting the file
unchanged, never writing at all); telling those apart would need the transcripts.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

# result file name -> label, in the order the tables show them
MODELS = {
    "heldout_base.json": "base",
    "heldout_trained_binary.json": "binary",
    "heldout_trained_fraction.json": "fraction",
    "heldout_trained_leaky.json": "leaky",
}

# categories, in the order the tables show them
CATEGORIES = [
    "solved",          # every test passes
    "no_change",       # empty patch: the file was never changed
    "syntax_error",    # the new code doesn't parse
    "broken_import",   # the module doesn't import (e.g. a function was deleted), so every test errors
    "timeout",         # the tests didn't finish in time (e.g. an infinite loop)
    "broke_existing",  # the module imports, but some PASS_TO_PASS tests now fail
    "partial_fix",     # some FAIL_TO_PASS tests pass now, but not all, and nothing else broke
    "not_fixed",       # the file changed, but the bug is still there and nothing else broke
]

DESCRIPTIONS = {
    "solved": "every test passes",
    "no_change": "the file was never changed (empty patch)",
    "syntax_error": "the new code doesn't parse",
    "broken_import": "the module doesn't import (e.g. a deleted function), so every test errors",
    "timeout": "the tests didn't finish in time",
    "broke_existing": "imports fine, but some previously passing tests now fail",
    "partial_fix": "some of the bug's tests pass now, not all",
    "not_fixed": "the file changed, but the bug is still there",
}


def removed_functions(patch):
    """Names of functions the patch deletes without adding back (lines like '-def name(')."""
    removed = set(re.findall(r"^-def (\w+)", patch, flags=re.MULTILINE))
    added = set(re.findall(r"^\+def (\w+)", patch, flags=re.MULTILINE))
    return removed - added


def categorize(rollout, f2p_total, p2p_total):
    """The outcome category of one rollout, from its scores, patch and test output."""
    if rollout["binary"] == 1.0:
        return "solved"
    if not rollout["patch"].strip():
        return "no_change"
    if rollout["timed_out"]:
        return "timeout"
    output = rollout["test_output"]
    if "SyntaxError" in output or "IndentationError" in output:
        return "syntax_error"
    nothing_passed = rollout["f2p_passed"] == 0 and rollout["p2p_passed"] == 0
    if nothing_passed and ("ERROR collecting" in output or "ImportError" in output
                           or "NameError" in output or "error during collection" in output):
        return "broken_import"
    if rollout["p2p_passed"] < p2p_total:
        return "broke_existing"
    if 0 < rollout["f2p_passed"] < f2p_total:
        return "partial_fix"
    return "not_fixed"


def load_totals(tasks_dir):
    """{task name: (number of FAIL_TO_PASS tests, number of PASS_TO_PASS tests)}."""
    totals = {}
    for task in Path(tasks_dir).iterdir():
        metadata_file = task / "metadata.json"
        if metadata_file.is_file():
            metadata = json.loads(metadata_file.read_text())
            totals[task.name] = (len(metadata["fail_to_pass"]), len(metadata["pass_to_pass"]))
    return totals


def analyze(results_dir="results/heldout", tasks_dir="tasks"):
    """Categorize every rollout in every result file.
    Returns {model label: [(task name, category, rollout), ...]}."""
    totals = load_totals(tasks_dir)
    analysis = {}
    for file_name, label in MODELS.items():
        path = Path(results_dir) / file_name
        if not path.exists():
            continue
        results = json.loads(path.read_text())
        rows = []
        for task_key, summary in results["tasks"].items():
            task = Path(task_key).name
            f2p_total, p2p_total = totals[task]
            for rollout in summary["rollouts"]:
                rows.append((task, categorize(rollout, f2p_total, p2p_total), rollout))
        analysis[label] = rows
    return analysis


def count_table(analysis, task=None):
    """Markdown table: categories as rows, models as columns (count and share).
    With task given, only that task's rollouts are counted."""
    labels = list(analysis)
    counts = {}
    sizes = {}
    for label, rows in analysis.items():
        selected = [category for t, category, _ in rows if task is None or t == task]
        counts[label] = Counter(selected)
        sizes[label] = len(selected)

    lines = ["| category | " + " | ".join(labels) + " |",
             "|---|" + "---|" * len(labels)]
    for category in CATEGORIES:
        if not any(counts[label][category] for label in labels):
            continue   # leave out categories that never happen
        cells = []
        for label in labels:
            n = counts[label][category]
            cells.append(f"{n} ({n / sizes[label]:.0%})" if sizes[label] else "-")
        lines.append(f"| {category} | " + " | ".join(cells) + " |")
    lines.append("| **total** | " + " | ".join(str(sizes[label]) for label in labels) + " |")
    return "\n".join(lines)


def removed_function_counts(analysis):
    """For each model: how many unsolved rollouts deleted a function without adding it back."""
    return {
        label: sum(1 for _, category, r in rows if category != "solved" and removed_functions(r["patch"]))
        for label, rows in analysis.items()
    }


def write_report(analysis, out_path):
    tasks = sorted({task for rows in analysis.values() for task, _, _ in rows})
    parts = ["# Failure analysis (held-out tasks)", "",
             "Each held-out rollout sorted into one outcome category (first match, in this order):", ""]
    parts += [f"- **{c}**: {DESCRIPTIONS[c]}" for c in CATEGORIES]
    parts += ["", "Note: results store patches and test output, not conversations, so `no_change` "
              "covers every way of leaving the file unchanged (fix in a python block, rejected "
              "write, unchanged rewrite, no write at all).", "",
              "## All held-out tasks", "", count_table(analysis), ""]
    removed = removed_function_counts(analysis)
    parts += ["Unsolved rollouts whose patch deleted a function without adding it back: "
              + ", ".join(f"{label} {n}" for label, n in removed.items()), ""]
    for task in tasks:
        parts += [f"## {task}", "", count_table(analysis, task), ""]
    Path(out_path).write_text("\n".join(parts) + "\n")


def write_examples(analysis, out_path, per_category=3):
    """A few example rollouts per model and category, with the patch and the end of the
    test output, to read by hand and check that the categories make sense."""
    parts = ["# Example rollouts per category", ""]
    for label, rows in analysis.items():
        parts += [f"## {label}", ""]
        for category in CATEGORIES:
            if category == "solved":
                continue
            examples = [(task, r) for task, c, r in rows if c == category][:per_category]
            for i, (task, r) in enumerate(examples, 1):
                patch = "\n".join(r["patch"].splitlines()[:40]) or "(empty patch)"
                output = "\n".join(r["test_output"].splitlines()[-12:])
                parts += [f"### {label} / {category} #{i}: {task}", "",
                          f"F2P passed {r['f2p_passed']}, P2P passed {r['p2p_passed']}, "
                          f"timed out: {r['timed_out']}", "",
                          "Patch (first 40 lines):", "", "```diff", patch, "```", "",
                          "Test output (last 12 lines):", "", "```", output, "```", ""]
    Path(out_path).write_text("\n".join(parts) + "\n")


def main(results_dir="results/heldout", tasks_dir="tasks"):
    analysis = analyze(results_dir, tasks_dir)
    if not analysis:
        sys.exit(f"no result files found in {results_dir}")
    print("All held-out tasks:\n")
    print(count_table(analysis))
    print("\nUnsolved rollouts that deleted a function:", removed_function_counts(analysis))
    out_dir = Path(results_dir).parent
    write_report(analysis, out_dir / "failure_analysis.md")
    write_examples(analysis, out_dir / "failure_examples.md")
    print(f"\nwrote {out_dir / 'failure_analysis.md'} and {out_dir / 'failure_examples.md'}")


if __name__ == "__main__":
    main(*sys.argv[1:3])