import json
from pathlib import Path

from failure_analysis import analyze, categorize, count_table, removed_functions

REPO_ROOT = Path(__file__).parent.parent


def rollout(binary=0.0, patch="--- a/x.py\n+++ b/x.py\n-a\n+b\n", f2p=0, p2p=5,
            timed_out=False, output=""):
    return {"binary": binary, "fraction": 0.0, "leaky": 1.0 if patch.strip() else 0.0,
            "f2p_passed": f2p, "p2p_passed": p2p, "timed_out": timed_out,
            "patch": patch, "test_output": output}


# ---------- categories ----------

def test_solved():
    assert categorize(rollout(binary=1.0, f2p=2, p2p=5), 2, 5) == "solved"


def test_empty_patch_is_no_change():
    assert categorize(rollout(patch=""), 2, 5) == "no_change"


def test_timeout():
    assert categorize(rollout(timed_out=True, p2p=0), 2, 5) == "timeout"


def test_syntax_error():
    out = "E     SyntaxError: invalid syntax\nERROR collecting test_x.py"
    assert categorize(rollout(p2p=0, output=out), 2, 5) == "syntax_error"


def test_broken_import():
    out = "ImportError while importing test module\nE   ImportError: cannot import name 'binary_search'"
    assert categorize(rollout(p2p=0, output=out), 2, 5) == "broken_import"


def test_broke_existing():
    assert categorize(rollout(f2p=2, p2p=3), 2, 5) == "broke_existing"


def test_partial_fix():
    assert categorize(rollout(f2p=1, p2p=5), 2, 5) == "partial_fix"


def test_not_fixed():
    assert categorize(rollout(f2p=0, p2p=5), 2, 5) == "not_fixed"


# ---------- removed functions ----------

def test_removed_functions():
    patch = "-def fibonacci(n):\n+def fibonacci(n):\n-def binary_search(items, target):\n"
    assert removed_functions(patch) == {"binary_search"}


# ---------- end to end on small fake result files ----------

def test_analyze_and_table(tmp_path):
    results_dir = tmp_path / "heldout"
    results_dir.mkdir()
    base = {"tasks": {"tasks/task_007_reverse_words": {"rollouts": [
        rollout(patch=""), rollout(patch=""), rollout(binary=1.0, f2p=2, p2p=3)]}}}
    trained = {"tasks": {"tasks/task_007_reverse_words": {"rollouts": [
        rollout(binary=1.0, f2p=2, p2p=3), rollout(binary=1.0, f2p=2, p2p=3), rollout(f2p=0, p2p=3)]}}}
    (results_dir / "heldout_base.json").write_text(json.dumps(base))
    (results_dir / "heldout_trained_binary.json").write_text(json.dumps(trained))

    analysis = analyze(results_dir, REPO_ROOT / "tasks")
    assert [c for _, c, _ in analysis["base"]] == ["no_change", "no_change", "solved"]
    assert [c for _, c, _ in analysis["binary"]] == ["solved", "solved", "not_fixed"]

    table = count_table(analysis)
    assert "| no_change | 2 (67%) | 0 (0%) |" in table
    assert "| solved | 1 (33%) | 2 (67%) |" in table