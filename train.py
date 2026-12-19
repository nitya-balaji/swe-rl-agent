import json
import random
import shutil
import statistics
import time
from pathlib import Path

from grader import score_rollout
from harness import run_rollout

# which score_rollout entry each reward name uses
REWARD_KEYS = {"binary": "reward_binary", "fraction": "reward_fraction", "leaky": "reward_leaky"}

DEFAULT_CONFIG = {
    "tasks": ["tasks/task_001_fibonacci"],
    "steps": 30,             # total training steps (one group + one update each)
    "group_size": 8,         # rollouts per group
    "lr": 1e-4,              # learning rate for the LoRA weights
    "reward": "binary",      # which reward to train on: binary / fraction / leaky
    "seed": 0,               # for reproducibility
    "checkpoint_every": 5,   # save a checkpoint every N steps
}


# ---------- tasks ----------

def tasks_in_split(split, tasks_dir="tasks"):
    """Paths of all tasks whose metadata.json has the given split ("train" or "heldout")."""
    found = []
    for task in sorted(Path(tasks_dir).iterdir()):
        metadata_file = task / "metadata.json"
        if metadata_file.is_file() and json.loads(metadata_file.read_text())["split"] == split:
            found.append(str(task))
    return found


def task_schedule(tasks, steps, seed):
    """Which task each step trains on. Shuffle the task list, go through it, reshuffle, repeat:
    every task is visited about equally often (unlike picking at random each step). Built from
    the seed alone, so a resumed run continues the same schedule, and runs with the same seed
    and tasks (e.g. the three reward ablation runs) see the same tasks in the same order."""
    rng = random.Random(seed)
    schedule = []
    while len(schedule) < steps:
        order = list(tasks)
        rng.shuffle(order)
        schedule.extend(order)
    return schedule[:steps]


# ---------- logging (one JSON record per line, so a crash never corrupts earlier steps) ----------

def append_log(log_path, record):
    with open(log_path, "a") as f:
        f.write(json.dumps(record) + "\n")


def read_log(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def truncate_log(log_path, last_step):
    """Keep only log records up to last_step. Used when resuming: steps after the
    last checkpoint will be redone, so their old records are removed."""
    kept = [r for r in read_log(log_path) if r["step"] <= last_step]
    Path(log_path).write_text("".join(json.dumps(r) + "\n" for r in kept))


def pick_rewards(scores, reward_name):
    """The training reward for each scored rollout."""
    return [s[REWARD_KEYS[reward_name]] for s in scores]


# ---------- checkpoints ----------

def save_checkpoint(run_dir, peft_model, optimizer, step):
    """Save the LoRA adapter, the optimizer state and the step number.
    Written to a temporary folder first and swapped in only once complete, so a
    disconnect in the middle of saving can't leave a half-written checkpoint."""
    import torch

    run_dir = Path(run_dir)
    final, tmp = run_dir / "checkpoint", run_dir / "checkpoint_tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    peft_model.save_pretrained(tmp / "adapter")
    torch.save({"step": step, "optimizer": optimizer.state_dict()}, tmp / "state.pt")
    if final.exists():
        shutil.rmtree(final)
    tmp.rename(final)


def setup_training(qwen, run_dir, lr):
    """Attach LoRA to the model, either fresh or from the run's checkpoint, and create
    the optimizer. Returns (the step to start from, the optimizer)."""
    import torch
    from peft import PeftModel

    from grpo import add_lora, enable_memory_saving

    if isinstance(qwen.model, PeftModel):
        raise RuntimeError(
            "This model already has a LoRA adapter (from an earlier cell?). "
            "Restart the session and load a fresh QwenModel before training."
        )

    checkpoint = Path(run_dir) / "checkpoint"
    if (checkpoint / "adapter").exists():
        # resume: load the saved adapter as trainable, then the optimizer state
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

    enable_memory_saving(qwen.model)   # gradient checkpointing for the update (less GPU memory)
    qwen.model.eval()                  # generation happens in evaluation mode
    return start_step, optimizer


# ---------- the loop ----------

def train(qwen, run_dir, config=None):
    """Run GRPO training. qwen is a loaded QwenModel (without LoRA); run_dir is a
    folder for the config, log and checkpoints. Rerunning with the same run_dir
    after a disconnect resumes from the last checkpoint."""
    import torch

    from grpo import compute_advantages, grpo_step

    config = {**DEFAULT_CONFIG, **(config or {})}
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(config, indent=2))
    log_path = run_dir / "log.jsonl"

    start_step, optimizer = setup_training(qwen, run_dir, config["lr"])
    truncate_log(log_path, start_step)   # drop records of steps that will be redone

    schedule = task_schedule(config["tasks"], config["steps"], config["seed"])
    # sampling seed: offset by the start step, so a resumed run doesn't replay the same samples
    torch.manual_seed(config["seed"] + start_step)

    for step in range(start_step, config["steps"]):
        started = time.time()
        task = schedule[step]

        # 1-2. a group of rollouts with the current model, scored by the grader
        group, scores = [], []
        for _ in range(config["group_size"]):
            rollout = run_rollout(task, qwen)
            group.append(rollout)
            scores.append(score_rollout(task, rollout))

        rewards = pick_rewards(scores, config["reward"])
        solved = pick_rewards(scores, "binary")   # always tracked, whatever we train on

        # 3-4. advantages; a group where every reward is equal has no signal
        advantages = compute_advantages(rewards)
        skipped = all(a == 0 for a in advantages)
        loss = None if skipped else grpo_step(qwen.model, group, advantages, optimizer)

        # 5. log
        record = {
            "step": step + 1,
            "task": task,
            "rewards": rewards,
            "mean_reward": statistics.fmean(rewards),
            "solve_rate": statistics.fmean(solved),
            "skipped": skipped,
            "loss": loss,
            "seconds": round(time.time() - started, 1),
            "patches": [r["patch"] for r in group],   # kept for failure analysis later
        }
        append_log(log_path, record)
        print(
            f"step {step + 1}/{config['steps']} | {Path(task).name:<26} | "
            f"mean reward {record['mean_reward']:.2f} | solved {sum(solved):.0f}/{len(solved)} | "
            f"{'skipped (no signal)' if skipped else f'loss {loss:+.4f}'} | {record['seconds']}s"
        )

        # 6. checkpoint every few steps, and at the end
        if (step + 1) % config["checkpoint_every"] == 0 or step + 1 == config["steps"]:
            save_checkpoint(run_dir, qwen.model, optimizer, step + 1)
            print(f"  checkpoint saved at step {step + 1}")

        del group                  # free the rollouts' token lists before the next step
        torch.cuda.empty_cache()   # hand cached GPU memory back, so it doesn't pile up between steps

    return read_log(log_path)