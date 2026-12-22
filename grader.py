import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_TIMEOUT = 30


def load_metadata(task_path):
    return json.loads((Path(task_path) / "metadata.json").read_text())


def grade(task_path, files, timeout=DEFAULT_TIMEOUT):
    task_path = Path(task_path)
    metadata = load_metadata(task_path)
    fail_to_pass = metadata["fail_to_pass"]
    pass_to_pass = metadata["pass_to_pass"]

    results = {name: False for name in fail_to_pass + pass_to_pass} #anything not reported as passing counts as failed
    timed_out = False
    output = ""

    #run the tests in a temp folder so the task folder never gets touched
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        for name, content in files.items():
            (tmp / name).write_text(content)

        for test_file in (task_path / "tests").iterdir():
            if test_file.is_file() and test_file.suffix == ".py":
                (tmp / test_file.name).write_text(test_file.read_text())

        (tmp / "pytest.ini").write_text("[pytest]\n") #empty ini so pytest doesn't pick up the repo's pytest.ini

        report = tmp / "report.xml"
        command = [
            sys.executable, "-m", "pytest", "-q",
            "-p", "no:cacheprovider",
            f"--junitxml={report}",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

        try:
            completed = subprocess.run(
                command, cwd=tmp, env=environment,
                capture_output=True, text=True, timeout=timeout,
            )
            output = completed.stdout + completed.stderr
        except subprocess.TimeoutExpired:
            timed_out = True
            output = f"timed out after {timeout}s"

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
        "output": output[-3000:], #last part only, the full output can get really long
    }


def reward_binary(result):
    return 1.0 if all(result["tests"].values()) else 0.0


def reward_fraction(result, patch):
    #doing nothing shouldn't get partial credit for tests that already passed
    if patch.strip() == "":
        return 0.0
    values = list(result["tests"].values())
    return sum(values) / len(values)


#deliberately broken reward for the ablation (pays for any change at all)
def reward_leaky(patch):
    return 1.0 if patch.strip() else 0.0


def score_rollout(task_path, rollout, timeout=DEFAULT_TIMEOUT):
    result = grade(task_path, rollout["files"], timeout=timeout)
    return {
        **result,
        "reward_binary": reward_binary(result),
        "reward_fraction": reward_fraction(result, rollout["patch"]),
        "reward_leaky": reward_leaky(rollout["patch"]),
    }