import json
import re
import sys
from collections import Counter
from pathlib import Path

from grader import grade

REQUIRED_FIELDS = ["task_id", "bug_category", "hint_in_source", "fail_to_pass", "pass_to_pass", "split"]
SPLITS = {"train", "heldout"}


def _read_files(folder):
    """{file name: contents} for the files directly inside a folder."""
    return {p.name: p.read_text() for p in sorted(Path(folder).iterdir()) if p.is_file()}


def validate_task(task_path):
    """Check one task folder. Returns a list of problems (an empty list means the task is valid)."""
    task = Path(task_path)
    problems = []

    # ---------- 1. structure ----------
    for folder in ("buggy", "fixed", "tests"):
        if not (task / folder).is_dir():
            problems.append(f"missing folder {folder}/")
    for file in ("issue.txt", "metadata.json"):
        if not (task / file).is_file():
            problems.append(f"missing file {file}")
    if problems:
        return problems   # the other checks need these to exist

    buggy = _read_files(task / "buggy")
    fixed = _read_files(task / "fixed")
    tests = {name: text for name, text in _read_files(task / "tests").items()
             if name.startswith("test_") and name.endswith(".py")}

    if not buggy:
        problems.append("buggy/ has no files")
    if sorted(buggy) != sorted(fixed):
        problems.append(f"buggy/ and fixed/ have different files: {sorted(buggy)} vs {sorted(fixed)}")
    elif buggy == fixed:
        problems.append("buggy/ and fixed/ are identical (there is no bug)")
    if not tests:
        problems.append("tests/ has no test_*.py files")
    if not (task / "issue.txt").read_text().strip():
        problems.append("issue.txt is empty")

    try:
        metadata = json.loads((task / "metadata.json").read_text())
    except json.JSONDecodeError as error:
        return problems + [f"metadata.json is not valid JSON: {error}"]
    for field in REQUIRED_FIELDS:
        if field not in metadata:
            problems.append(f"metadata.json is missing '{field}'")
    if metadata.get("task_id") not in (None, task.name):
        problems.append(f"task_id '{metadata['task_id']}' doesn't match the folder name '{task.name}'")
    if "split" in metadata and metadata["split"] not in SPLITS:
        problems.append(f"split must be one of {sorted(SPLITS)}, not '{metadata['split']}'")
    if "source_file" in metadata and metadata["source_file"] not in buggy:
        problems.append(f"source_file '{metadata['source_file']}' is not in buggy/")

    # ---------- 2. every file ends with a newline ----------
    for folder, files in (("buggy", buggy), ("fixed", fixed), ("tests", tests)):
        for name, text in files.items():
            if text and not text.endswith("\n"):
                problems.append(f"{folder}/{name} doesn't end with a newline")
    issue = (task / "issue.txt").read_text()
    if issue and not issue.endswith("\n"):
        problems.append("issue.txt doesn't end with a newline")

    # ---------- 3. hidden tests import the source by bare module name ----------
    module_names = {Path(name).stem for name in buggy if name.endswith(".py")}
    for name, text in tests.items():
        imported = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", text, flags=re.MULTILINE)
        if any(module == "tasks" or module.startswith("tasks.") for module in imported):
            problems.append(f"tests/{name} imports through a 'tasks.' path; "
                            f"use the bare module name (e.g. 'from source_file import ...')")
        if not module_names & set(imported):
            problems.append(f"tests/{name} doesn't import any source module by bare name "
                            f"(expected one of {sorted(module_names)})")

    # ---------- 4. test lists match the test functions ----------
    f2p = metadata.get("fail_to_pass", [])
    p2p = metadata.get("pass_to_pass", [])
    defined = set()
    for text in tests.values():
        defined |= set(re.findall(r"^def (test_\w+)\(", text, flags=re.MULTILINE))
    if not f2p:
        problems.append("fail_to_pass is empty: some test must catch the bug")
    for name in sorted(set(f2p) | set(p2p)):
        if name not in defined:
            problems.append(f"metadata lists '{name}', but no test function has that name")
    for name in sorted(set(f2p) & set(p2p)):
        problems.append(f"'{name}' is in both fail_to_pass and pass_to_pass")
    for name in sorted(defined - set(f2p) - set(p2p)):
        problems.append(f"test '{name}' isn't listed in fail_to_pass or pass_to_pass "
                        f"(the grader would ignore its result)")

    if problems:
        return problems   # don't run the tests on a task with a broken setup

    # ---------- 5. behavior: run the hidden tests with the real grader ----------
    on_buggy = grade(task, buggy)
    for name in f2p:
        if on_buggy["tests"][name]:
            problems.append(f"FAIL_TO_PASS test '{name}' passes on the buggy code (it doesn't catch the bug)")
    for name in p2p:
        if not on_buggy["tests"][name]:
            problems.append(f"PASS_TO_PASS test '{name}' fails on the buggy code")

    on_fixed = grade(task, fixed)
    for name, passed in on_fixed["tests"].items():
        if not passed:
            problems.append(f"test '{name}' fails on the fixed code")
    if problems and (on_buggy["timed_out"] or on_fixed["timed_out"]):
        problems.append("the test run timed out (an infinite loop, or a test that is too slow?)")

    return problems


def validate_all(tasks_dir="tasks"):
    """Validate every task folder and print a report plus a summary of the task set.
    Returns True if every task is valid."""
    task_dirs = sorted(p for p in Path(tasks_dir).iterdir() if p.is_dir())
    all_ok = True
    splits, categories, hints = Counter(), Counter(), Counter()

    for task in task_dirs:
        problems = validate_task(task)
        if problems:
            all_ok = False
            print(f"FAIL  {task.name}")
            for problem in problems:
                print(f"      - {problem}")
        else:
            print(f"ok    {task.name}")
            metadata = json.loads((task / "metadata.json").read_text())
            splits[metadata["split"]] += 1
            categories[metadata["bug_category"]] += 1
            hints["with hint" if metadata["hint_in_source"] else "no hint"] += 1

    print(f"\n{len(task_dirs)} tasks, {sum(splits.values())} valid")
    print("splits:     ", dict(splits))
    print("categories: ", dict(categories))
    print("hints:      ", dict(hints))
    return all_ok


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "tasks"
    sys.exit(0 if validate_all(folder) else 1)