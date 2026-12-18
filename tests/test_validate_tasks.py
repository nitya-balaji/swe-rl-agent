import json
from pathlib import Path

from validate_tasks import validate_task

REPO_ROOT = Path(__file__).parent.parent

BUGGY = "def add(a, b):\n    return a - b\n\n\ndef mul(a, b):\n    return a * b\n"
FIXED = "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n    return a * b\n"
TESTS = (
    "from calc import add, mul\n\n\n"
    "def test_add():\n    assert add(2, 3) == 5\n\n\n"
    "def test_mul():\n    assert mul(2, 3) == 6\n"
)


def make_task(root, name="task_900_calc", buggy=BUGGY, fixed=FIXED, tests=TESTS, **metadata_changes):
    """Write a small valid task (add() subtracts instead of adding) into root/name,
    with any pieces replaced to break it on purpose."""
    task = Path(root) / name
    for folder in ("buggy", "fixed", "tests"):
        (task / folder).mkdir(parents=True)
    (task / "buggy" / "calc.py").write_text(buggy)
    (task / "fixed" / "calc.py").write_text(fixed)
    (task / "tests" / "test_calc.py").write_text(tests)
    (task / "issue.txt").write_text("add(2, 3) returns -1 instead of 5.\n")
    metadata = {
        "task_id": name,
        "source_file": "calc.py",
        "bug_category": "wrong_operator",
        "hint_in_source": False,
        "fail_to_pass": ["test_add"],
        "pass_to_pass": ["test_mul"],
        "split": "train",
        **metadata_changes,
    }
    (task / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    return task


def test_valid_task_has_no_problems(tmp_path):
    assert validate_task(make_task(tmp_path)) == []


def test_real_task_001_is_valid():
    assert validate_task(REPO_ROOT / "tasks" / "task_001_fibonacci") == []


def test_catches_import_through_tasks_path(tmp_path):
    bad_tests = TESTS.replace("from calc import", "from tasks.task_900_calc.buggy.calc import")
    problems = validate_task(make_task(tmp_path, tests=bad_tests))
    assert any("tasks." in p for p in problems)


def test_catches_missing_final_newline(tmp_path):
    problems = validate_task(make_task(tmp_path, fixed=FIXED.rstrip("\n")))
    assert any("newline" in p for p in problems)


def test_catches_fail_to_pass_test_that_passes_on_buggy_code(tmp_path):
    # test_mul passes on the buggy code, so listing it as FAIL_TO_PASS is wrong
    problems = validate_task(make_task(tmp_path, fail_to_pass=["test_add", "test_mul"], pass_to_pass=[]))
    assert any("passes on the buggy code" in p for p in problems)


def test_catches_listed_test_that_does_not_exist(tmp_path):
    problems = validate_task(make_task(tmp_path, pass_to_pass=["test_mul", "test_divide"]))
    assert any("test_divide" in p for p in problems)


def test_catches_unlisted_test(tmp_path):
    problems = validate_task(make_task(tmp_path, pass_to_pass=[]))
    assert any("isn't listed" in p for p in problems)


def test_catches_task_id_mismatch(tmp_path):
    problems = validate_task(make_task(tmp_path, task_id="task_999_wrong"))
    assert any("task_id" in p for p in problems)


def test_catches_identical_buggy_and_fixed(tmp_path):
    problems = validate_task(make_task(tmp_path, buggy=FIXED))
    assert any("identical" in p for p in problems)