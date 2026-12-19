from collections import Counter
from pathlib import Path

from train import append_log, pick_rewards, read_log, task_schedule, tasks_in_split, truncate_log

REPO_ROOT = Path(__file__).parent.parent


# ---------- logging ----------

def test_log_round_trip(tmp_path):
    log = tmp_path / "log.jsonl"
    append_log(log, {"step": 1, "mean_reward": 0.5})
    append_log(log, {"step": 2, "mean_reward": 0.75})
    assert read_log(log) == [{"step": 1, "mean_reward": 0.5}, {"step": 2, "mean_reward": 0.75}]


def test_missing_log_reads_as_empty(tmp_path):
    assert read_log(tmp_path / "nothing_here.jsonl") == []


def test_truncate_log_drops_steps_after_checkpoint(tmp_path):
    # e.g. a checkpoint at step 5, but steps 6 and 7 were logged before a disconnect
    log = tmp_path / "log.jsonl"
    for step in range(1, 8):
        append_log(log, {"step": step})
    truncate_log(log, last_step=5)
    assert [r["step"] for r in read_log(log)] == [1, 2, 3, 4, 5]


# ---------- rewards ----------

def test_pick_rewards():
    scores = [
        {"reward_binary": 1.0, "reward_fraction": 1.0, "reward_leaky": 1.0},
        {"reward_binary": 0.0, "reward_fraction": 0.71, "reward_leaky": 1.0},
    ]
    assert pick_rewards(scores, "binary") == [1.0, 0.0]
    assert pick_rewards(scores, "fraction") == [1.0, 0.71]
    assert pick_rewards(scores, "leaky") == [1.0, 1.0]


# ---------- task schedule and split ----------

def test_schedule_visits_tasks_evenly():
    tasks = [f"t{i}" for i in range(14)]
    counts = Counter(task_schedule(tasks, steps=40, seed=0))
    assert set(counts) == set(tasks)              # every task is visited
    assert set(counts.values()) <= {2, 3}         # 40 steps / 14 tasks: 2 or 3 visits each


def test_schedule_is_repeatable():
    tasks = ["a", "b", "c"]
    assert task_schedule(tasks, 10, seed=0) == task_schedule(tasks, 10, seed=0)
    assert task_schedule(tasks, 10, seed=0) != task_schedule(tasks, 10, seed=1)


def test_tasks_in_split_matches_the_real_split():
    train_tasks = tasks_in_split("train", REPO_ROOT / "tasks")
    heldout_tasks = tasks_in_split("heldout", REPO_ROOT / "tasks")
    assert len(train_tasks) == 14
    assert len(heldout_tasks) == 6
    assert not set(train_tasks) & set(heldout_tasks)