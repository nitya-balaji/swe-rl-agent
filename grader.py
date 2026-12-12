import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_TIMEOUT = 30  # seconds; protects against infinite loops in the model's code


def load_metadata(task_path):
    return json.loads((Path(task_path) / "metadata.json").read_text())


def grade(task_path, files, timeout=DEFAULT_TIMEOUT):
    """Run the task's hidden tests against the given files (file name -> contents).

    Returns a dict:
      tests       {test name: True/False} for every FAIL_TO_PASS and PASS_TO_PASS test
      f2p_passed / f2p_total, p2p_passed / p2p_total
      timed_out   True if the test run hit the timeout (then every test counts as failed)
      output      pytest's own output (the end of it), for debugging and failure analysis
    """
    task_path = Path(task_path)
    metadata = load_metadata(task_path)
    fail_to_pass = metadata["fail_to_pass"]
    pass_to_pass = metadata["pass_to_pass"]

    # every test starts as failed; only tests the report shows as passing flip to True.
    # so crashes, import errors and timeouts all count as failures automatically
    results = {name: False for name in fail_to_pass + pass_to_pass}
    timed_out = False
    output = ""

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        # 1. the agent's final files
        for name, content in files.items():
            (tmp / name).write_text(content)

        # 2. the hidden tests, written last so nothing from the agent can replace them
        for test_file in (task_path / "tests").iterdir():
            if test_file.is_file() and test_file.suffix == ".py":
                (tmp / test_file.name).write_text(test_file.read_text())

        # 3. an empty pytest config here, so pytest never picks up settings from
        #    somewhere else (like the repo's pytest.ini)
        (tmp / "pytest.ini").write_text("[pytest]\n")

        report = tmp / "report.xml"
        command = [
            sys.executable, "-m", "pytest", "-q",
            "-p", "no:cacheprovider",       # don't leave a .pytest_cache folder behind
            f"--junitxml={report}",         # machine-readable results
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}  # no __pycache__

        try:
            completed = subprocess.run(
                command, cwd=tmp, env=environment,
                capture_output=True, text=True, timeout=timeout,
            )
            output = completed.stdout + completed.stderr
        except subprocess.TimeoutExpired:
            timed_out = True
            output = f"timed out after {timeout}s"

        # 4. read which tests passed
        if not timed_out and report.exists():
            for case in ET.parse(report).getroot().iter("testcase"):
                name = case.get("name")
                failed = any(child.tag in ("failure", "error", "skipped") for child in case)
                if name in results and not failed:
                    results[name] = True

    return {
        "tests": results,
        "f2p_passed": sum(results[name] for name in fail_to_pass),
        "f2p_total": len(fail_to_pass),
        "p2p_passed": sum(results[name] for name in pass_to_pass),
        "p2p_total": len(pass_to_pass),
        "timed_out": timed_out,
        "output": output[-3000:],   # the end of pytest's output is where the errors are
    }


# ---------- reward functions (the three variants for the ablation) ----------

def reward_binary(result):
    """1.0 only if every test passes (the bug is fixed and nothing else broke)."""
    return 1.0 if all(result["tests"].values()) else 0.0


def reward_fraction(result, patch):
    """The fraction of all tests that pass. An empty patch scores 0: otherwise
    doing nothing would already earn the PASS_TO_PASS share (5/7 on task_001)."""
    if patch.strip() == "":
        return 0.0
    values = list(result["tests"].values())
    return sum(values) / len(values)


def reward_leaky(patch):
    """The leaky proxy: 1.0 for any non-empty patch, whether or not it fixes anything."""
    return 1.0 if patch.strip() else 0.0


def score_rollout(task_path, rollout, timeout=DEFAULT_TIMEOUT):
    """Grade one rollout and compute all three rewards."""
    result = grade(task_path, rollout["files"], timeout=timeout)
    return {
        **result,
        "reward_binary": reward_binary(result),
        "reward_fraction": reward_fraction(result, rollout["patch"]),
        "reward_leaky": reward_leaky(rollout["patch"]),
    }