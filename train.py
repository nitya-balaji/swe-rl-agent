import json
import random
import shutil
import statistics
import time
from pathlib import Path

from grader import score_rollout
from harness import run_rollout

REWARD_KEYS = {"binary": "reward_binary", "fraction": "reward_fraction", "leaky": "reward_leaky"}

DEFAULT_CONFIG = {
    "tasks": ["tasks/task_001_fibonacci"],
    "steps": 30,
    "group_size": 8,
    "lr": 1e-4,
    "reward": "binary",
    "seed": 0,
    "checkpoint_every": 5,
}


def tasks_in_split(split, tasks_dir="tasks"):
    found = []
    for task in sorted(Path(tasks_dir).iterdir()):
        metadata_file = task / "metadata.json"
        if metadata_file.is_file() and json.loads(metadata_file.read_text())["split"] == split:
            found.append(str(task))
    return found


#every task once per round in a shuffled order
def task_schedule(tasks, steps, seed):
    rng = random.Random(seed)
    schedule = []
    while len(schedule) < steps:
        order = list(tasks)
        rng.shuffle(order)
        schedule.extend(order)
    return schedule[:steps]


def append_log(log_path, record):
    with open(log_path, "a") as f:
        f.write(json.dumps(record) + "\n")


def read_log(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


#when resuming, drop log lines from steps after the checkpoint (they get redone)
def truncate_log(log_path, last_step):
    kept = [r for r in read_log(log_path) if r["step"] <= last_step]
    Path(log_path).write_text("".join(json.dumps(r) + "\n" for r in kept))


def pick_rewards(scores, reward_name):
    return [s[REWARD_KEYS[reward_name]] for s in scores]


def save_checkpoint(run_dir, peft_model, optimizer, step):
    import torch

    run_dir = Path(run_dir)
    #save to a tmp folder first then rename, so a crash mid-save doesn't break the old checkpoint
    final, tmp = run_dir / "checkpoint", run_dir / "checkpoint_tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    peft_model.save_pretrained(tmp / "adapter")
    torch.save({"step": step, "optimizer": optimizer.state_dict()}, tmp / "state.pt")
    if final.exists():
        shutil.rmtree(final)
    tmp.rename(final)


def setup_training(qwen, run_dir, lr):
    import torch
    from peft import PeftModel

    from grpo import add_lora, enable_memory_saving

    #happens if a cell gets rerun in the same session
    if isinstance(qwen.model, PeftModel):
        raise RuntimeError(
            "This model already has a LoRA adapter (from an earlier cell?). "
            "Restart the session and load a fresh QwenModel before training."
        )

    checkpoint = Path(run_dir) / "checkpoint"
    #resume
    if (checkpoint / "adapter").exists():
        qwen.model = PeftModel.from_pretrained(qwen.model, checkpoint / "adapter", is_trainable=True)
        trainable = [p for p in qwen.model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(trainable, lr=lr)
        state = torch.load(checkpoint / "state.pt", map_location=qwen.device)
        optimizer.load_state_dict(state["optimizer"])
        start_step = state["step"]
        print(f"resuming from checkpoint at step {start_step}")
    else:
        qwen.model = add_lora(qwen.model)
        trainable = [p for p in qwen.model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(trainable, lr=lr)
        start_step = 0
        print("starting a new run")

    enable_memory_saving(qwen.model)
    qwen.model.eval()
    return start_step, optimizer


def train(qwen, run_dir, config=None):
    import torch

    from grpo import compute_advantages, grpo_step

    config = {**DEFAULT_CONFIG, **(config or {})}
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(config, indent=2))
    log_path = run_dir / "log.jsonl"

    start_step, optimizer = setup_training(qwen, run_dir, config["lr"])
    truncate_log(log_path, start_step)

    schedule = task_schedule(config["tasks"], config["steps"], config["seed"])
    torch.manual_seed(config["seed"] + start_step) #different seed after a resume so we don't replay the same rollouts

    for step in range(start_step, config["steps"]):
        started = time.time()
        task = schedule[step]

        group, scores = [], []
        for _ in range(config["group_size"]):
            rollout = run_rollout(task, qwen)
            group.append(rollout)
            scores.append(score_rollout(task, rollout))

        rewards = pick_rewards(scores, config["reward"])
        solved = pick_rewards(scores, "binary") #always track real solves, even when training on fraction/leaky

        advantages = compute_advantages(rewards)
        skipped = all(a == 0 for a in advantages) #all advantages 0 -> step skipped
        loss = None if skipped else grpo_step(qwen.model, group, advantages, optimizer)

        record = {
            "step": step + 1,
            "task": task,
            "rewards": rewards,
            "mean_reward": statistics.fmean(rewards),
            "solve_rate": statistics.fmean(solved),
            "skipped": skipped,
            "loss": loss,
            "seconds": round(time.time() - started, 1),
            "patches": [r["patch"] for r in group],
        }
        append_log(log_path, record)
        print(
            f"step {step + 1}/{config['steps']} | {Path(task).name:<26} | "
            f"mean reward {record['mean_reward']:.2f} | solved {sum(solved):.0f}/{len(solved)} | "
            f"{'skipped (no signal)' if skipped else f'loss {loss:+.4f}'} | {record['seconds']}s"
        )

        if (step + 1) % config["checkpoint_every"] == 0 or step + 1 == config["steps"]:
            save_checkpoint(run_dir, qwen.model, optimizer, step + 1)
            print(f"  checkpoint saved at step {step + 1}")

        #free memory before the next step (OOM fix)
        del group
        torch.cuda.empty_cache()

    return read_log(log_path)