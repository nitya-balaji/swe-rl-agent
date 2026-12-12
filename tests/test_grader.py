from pathlib import Path

from grader import grade, reward_binary, reward_fraction, reward_leaky, score_rollout
from harness import run_rollout
from mock_env import MockEnv
from scripted_model import scripted_model

REPO_ROOT = Path(__file__).parent.parent
TASK = REPO_ROOT / "tasks" / "task_001_fibonacci"

FIXED_LINE = "    return fibonacci(n-1) + fibonacci(n-2)\n"


def fixed_text():
    text = (TASK / "fixed" / "source_file.py").read_text()
    return text if text.endswith("\n") else text + "\n"


def source(text):
    """Files dict with just source_file.py."""
    return {"source_file.py": text}


# ---------- grading ----------
# assertions that expect tests to PASS attach pytest's output, so a failure shows the real error

def test_buggy_code_fails_only_fail_to_pass():
    result = grade(TASK, MockEnv(TASK).files)
    assert result["f2p_passed"] == 0, result["output"]
    assert result["p2p_passed"] == result["p2p_total"], result["output"]
    assert reward_binary(result) == 0.0


def test_reference_fix_passes_everything():
    result = grade(TASK, source(fixed_text()))
    assert all(result["tests"].values()), result["output"]
    assert reward_binary(result) == 1.0


def test_alternative_fix_is_accepted():
    # a different correct fix (a loop instead of recursion), with binary_search kept:
    # the grader checks behavior, not whether the code matches the reference fix
    loop_version = (
        "    a, b = 0, 1\n"
        "    for _ in range(n):\n"
        "        a, b = b, a + b\n"
        "    return a\n"
    )
    assert FIXED_LINE in fixed_text(), "FIXED_LINE doesn't match the fixed file exactly"
    result = grade(TASK, source(fixed_text().replace(FIXED_LINE, loop_version)))
    assert reward_binary(result) == 1.0, result["output"]


def test_deleting_a_function_fails_everything():
    # like the 1.5B's rollout: fibonacci fixed, but binary_search deleted.
    # the test file imports both, so the import fails and every test errors
    text = fixed_text()
    without_binary_search = text[:text.index("def binary_search")]
    result = grade(TASK, source(without_binary_search))
    assert not any(result["tests"].values())


def test_syntax_error_fails_everything():
    result = grade(TASK, source(fixed_text() + "def broken(:\n"))
    assert not any(result["tests"].values())


def test_infinite_loop_times_out():
    assert FIXED_LINE in fixed_text(), "FIXED_LINE doesn't match the fixed file exactly"
    looping = fixed_text().replace(FIXED_LINE, "    while True:\n        pass\n")
    result = grade(TASK, source(looping), timeout=5)
    assert result["timed_out"], result["output"]
    assert not any(result["tests"].values())


def test_grading_leaves_task_folder_unchanged():
    before = sorted(p.name for p in TASK.rglob("*"))
    grade(TASK, source(fixed_text()))
    after = sorted(p.name for p in TASK.rglob("*"))
    assert before == after


# ---------- rewards ----------

def test_fraction_reward_is_zero_for_empty_patch():
    result = grade(TASK, MockEnv(TASK).files)   # buggy code: 5 of 7 tests pass
    assert reward_fraction(result, patch="") == 0.0


def test_fraction_reward_counts_passing_tests():
    result = grade(TASK, MockEnv(TASK).files)
    assert reward_fraction(result, patch="some change") == 5 / 7, result["output"]


def test_leaky_reward_pays_for_any_patch():
    assert reward_leaky("") == 0.0
    assert reward_leaky("--- a/x\n+++ b/x\n-junk\n+more junk\n") == 1.0


# ---------- a full rollout, end to end ----------

def test_scripted_rollout_scores_full_marks():
    rollout = run_rollout(TASK, scripted_model)
    scores = score_rollout(TASK, rollout)
    assert scores["reward_binary"] == 1.0, scores["output"]
    assert scores["reward_fraction"] == 1.0
    assert scores["reward_leaky"] == 1.0