# SWE Reinforcement Learning Agent

A reinforcement learning project that trains Qwen2.5-Coder-1.5B-Instruct to fix bugs in small Python repositories, using a reward that comes from actually running the tests. The model works through a shell-like environment, reads files, writes a fix, and gets graded by hidden tests it never sees. It started as an attempt to get a single GRPO update working on a mock environment and ended up as a full pipeline with a custom task set, a test-based reward, a real training loop, a held-out evaluation, a reward ablation, and a failure analysis of where the model still goes wrong.

## Project Overview

Agents that fix real bugs in real codebases are usually trained by huge labs with huge models. The question for this project was much smaller. **Can Qwen2.5-Coder-1.5B-Instruct, trained for 40 steps on a free GPU, get measurably better at fixing bugs it has never seen, and does the way you reward it matter?**

Answering that honestly required three things that a toy demo doesn't have. First, a reward that can't be faked, meaning the model only gets credit if the tests pass. Second, a set of tasks the model is never trained on, so improvement can't just be memorization. Third, a way to check whether the model learned to fix bugs or just learned to make the reward go up. The reward ablation and the failure analysis exist for that third point.

---

## Solution

### Task Set

I wrote 20 small bug-fix tasks, each one a tiny Python repository with one buggy file, an issue description, and a set of hidden tests.

| Property | Value |
|:---------|:------|
| Total tasks | 20 |
| Train / held-out split | 14 / 6 |
| Bug categories | 13 (off-by-one, wrong operator, mutable default argument, wrong base case, etc.) |
| Tasks with two bugs | 2 (task_016, task_017) |
| Tasks with a hint comment in the source | 7 |

Each task's hidden tests are split into two groups:

- **Fail-to-pass (F2P):** tests that fail on the buggy code and must pass after the fix. These check that the bug is actually fixed.
- **Pass-to-pass (P2P):** tests that already pass on the buggy code and must still pass after the fix. These check that the model didn't break something else on the way.

Every task is checked by `validate_tasks.py` before it's used. The F2P tests have to fail on the buggy code, everything has to pass on the reference fix, and the test imports have to work from inside the grader's temp folder.

The 6 held-out tasks were chosen before any training by measuring the base model on all 20 tasks (87/200 = 43.5% overall) and picking tasks across easy, medium, and hard solve rates, so the held-out set isn't all easy or all impossible. The held-out tasks are `003 is_prime`, `004 max_of_list`, `006 factorial`, `007 reverse_words`, `018 mutable_default`, and `019 running_totals`. The model never trains on them.

### Environment & Harness

The model doesn't get to run arbitrary code. It works inside a mock environment (`mock_env.py`) that keeps the repository as an in-memory file system and supports three commands:

- `ls` to list files
- `cat <file>` to read a file
- `cat > <file> <<'EOF' ... EOF` to overwrite a file

It can't create new files, can't append, and gets a clear error message (with the list of available commands) if it tries anything else. Each attempt, called a rollout, gets at most 4 turns. At the end, the environment produces a unified diff of what changed.

The harness (`harness.py`) handles everything between the model and the environment. That includes the system prompt, a worked example given as real chat messages, pulling the command out of the model's reply, and cutting the reply off after the first command so the model can't keep talking past it.

### Reward

The grader (`grader.py`) copies the model's final files and the hidden tests into a temp folder, runs pytest in a subprocess with a 30 second timeout, and reads the results from a JUnit XML report. Any test that isn't reported as passing counts as failed, so a crash or timeout can never be mistaken for success.

Three rewards are computed from the same grading result:

| Reward | Definition | Purpose |
|:-------|:-----------|:--------|
| **Binary** | 1 if every F2P and P2P test passes, else 0 | The main reward. Strict and honest. |
| **Fraction** | Share of all tests that pass (0 if the model changed nothing) | Partial credit. Gives signal on hard tasks where binary is always 0. |
| **Leaky** | 1 if the model changed anything at all, else 0 | Deliberately broken. Pays for effort, not correctness. |

### Training (GRPO)

Training uses GRPO with a LoRA adapter on Qwen2.5-Coder-1.5B-Instruct. For each step:

1. **Pick a task:** The schedule is balanced, every task appears once per round in a shuffled order, so no task is over-represented.
2. **Run rollouts:** The model attempts that task 8 times.
3. **Compute advantages:** Each rollout is graded and its advantage is `(reward − group mean) / group std`. A rollout that did better than its siblings gets pushed up, one that did worse gets pushed down.
4. **Skip ties:** If all 8 rewards are the same (all solved or all failed), there's nothing to compare, so the step is skipped.
5. **Update:** Compute the log probability of every token the model generated, using the exact token IDs from generation (no re-tokenizing), and update the LoRA weights.

| Setting | Value |
|:--------|:------|
| Base model | Qwen2.5-Coder-1.5B-Instruct (float16) |
| LoRA | r = 8, alpha = 16, on q/k/v/o projections, 2.18M trainable parameters (0.14%) |
| Group size | 8 rollouts per step |
| Steps | 40 (about 3 rounds over the 14 training tasks) |
| Learning rate | 1e-4 |
| Sampling | temperature 0.8, max 512 new tokens per turn, max 4 turns |
| Seed | 0 |
| Hardware | single T4 GPU (16 GB) |

### Methodology

The final setup is not what I started with. Most of the work was figuring out why things didn't work.

**Phase 1: Qwen2.5-Coder-0.5B couldn't follow the format.** The first version used Qwen2.5-Coder-0.5B-Instruct. It almost never produced a valid command, it would write Python code blocks instead of shell commands, try commands that didn't exist, or keep talking after the command. I fixed what I could on the harness side by putting the error first in every error message, showing the file list up front, giving a full worked example as real chat turns, accepting plain code fences and bare commands, and truncating after the first command. That helped, but Qwen 0.5B still couldn't reliably do the task, so I switched to Qwen2.5-Coder-1.5B-Instruct.

**Phase 2: Proving the training loop works at all.** Before training on all tasks, I trained on a single task (task_001) for 30 steps to make sure the loop could actually learn something. Solve rate went from 45% (9/20) to 95% (19/20) on that task. That doesn't show generalization, but it shows the gradients, log probs, and LoRA updates are wired correctly.

**Phase 3: Running out of memory.** The first full training run crashed with a CUDA out-of-memory error at step 16, on a task with a long file. Turning on gradient checkpointing, clearing the cache between steps, disabling the KV cache during the training forward pass, and running backward one turn at a time fixed it. Checkpoints are saved every 5 steps, so the run resumed from step 15 instead of starting over.

**Phase 4: Moving off Colab.** I hit the free Colab GPU limit partway through, so all the final training and evaluation runs were done on Kaggle notebooks (T4 GPU), running in the background.

### Reward Ablation

To see whether the reward choice matters, I trained three separate models with identical settings, only changing the reward between binary, fraction, and leaky. All three start from the same base model, use the same seed and the same task schedule, and are evaluated the same way.

Going in, my predictions were:

- **Fraction** would do at least as well as binary, since partial credit gives signal on tasks where binary is almost always 0.
- **Leaky** would do worse, since it rewards any change, including wrong ones, so the model should learn to rewrite files without caring if the fix is right.

### Failure Analysis

Solve rate alone doesn't say why a rollout failed. `failure_analysis.py` puts every held-out rollout (120 per model, 480 total) into exactly one category, checked in this order:

| Category | Meaning |
|:---------|:--------|
| `solved` | All tests pass |
| `no_change` | The model never wrote a file |
| `syntax_error` | The written file doesn't parse |
| `broken_import` | The tests can't import the file (e.g. a function was deleted or renamed) |
| `timeout` | The tests took longer than 30 seconds |
| `broke_existing` | The bug got fixed, but a test that used to pass now fails |
| `partial_fix` | Some but not all of the F2P tests pass |
| `not_fixed` | The file was changed, but none of the F2P tests pass |

---

## Results

### Held-Out Solve Rate

Each model was run 20 times on each of the 6 held-out tasks (120 rollouts per model, seed 1). P-values are a two-proportion z-test against the base model.

| Model | Solved | Solve Rate | 95% CI | vs. Base |
|:------|:-------|:-----------|:-------|:---------|
| Base (no training) | 63/120 | 52.5% | 44–61% | – |
| **Binary reward** | **81/120** | **67.5%** | **59–75%** | **+15.0 pts (p = 0.018)** |
| Fraction reward | 74/120 | 61.7% | 53–70% | +9.2 pts (p = 0.15) |
| Leaky reward | 76/120 | 63.3% | 54–71% | +10.8 pts (p = 0.089) |

![Held-out solve rate](results/figures/heldout_overall.png)

The binary model improved by 15 points on tasks it never trained on, and that's the only result that's significant at the rollout level. The three trained models can't be told apart from each other (p = 0.34 to 0.79 between any pair).

### Per Task

| Task | Base | Binary | Fraction | Leaky |
|:-----|:-----|:-------|:---------|:------|
| 003 is_prime | 12/20 | 17/20 | 16/20 | 14/20 |
| 004 max_of_list | 15/20 | 18/20 | 14/20 | 14/20 |
| 006 factorial | 13/20 | 12/20 | 14/20 | 11/20 |
| 007 reverse_words | 6/20 | 15/20 | 13/20 | 16/20 |
| 018 mutable_default | 14/20 | 12/20 | 13/20 | 12/20 |
| 019 running_totals | 3/20 | 7/20 | 4/20 | 9/20 |

![Held-out solve rate per task](results/figures/heldout_per_task.png)

Most of the gain comes from 007 and 019, the two tasks the base model was worst at. On 006 and 018 the trained models are flat or slightly worse. With only 6 tasks, this matters. A task-level test (sign-flip permutation over the 6 tasks) gives p = 0.156 for the binary model, and p = 0.19 if task 007 is removed. So the improvement is real at the rollout level, but 6 tasks isn't enough to say it holds across task types.

### Training Curves

| Run | Round 1 | Round 2 | Round 3 | Skipped Steps |
|:----|:--------|:--------|:--------|:--------------|
| Binary | 37% | 38% | 45% | 7 |
| Fraction | 42% | 43% | 49% | 2 |
| Leaky | 36% | 49% | 54% | 12 |

![Training solve rate per round](results/figures/training_rounds.png)

The leaky run's training curve looks the best, but that's misleading. Its training reward climbed from 0.72 to 0.90, and in 11 steps every rollout got a reward of 1.0 even though some of them didn't fix the bug. Since all 8 rewards were equal, those steps were skipped, which is why it has the most skipped steps. The gap between what leaky pays for and what actually got fixed is the shaded area below.

![Leaky reward vs real fixes](results/figures/leaky_reward_vs_solve.png)

### What the Failure Analysis Showed

| Category | Base | Binary | Fraction | Leaky |
|:---------|:-----|:-------|:---------|:------|
| solved | 63 (52%) | 81 (68%) | 74 (62%) | 76 (63%) |
| no_change | 32 (27%) | 9 (8%) | 18 (15%) | 9 (8%) |
| broken_import | 3 (2%) | 1 (1%) | 5 (4%) | 6 (5%) |
| broke_existing | 12 (10%) | 21 (18%) | 16 (13%) | 21 (18%) |
| partial_fix | 0 (0%) | 1 (1%) | 2 (2%) | 1 (1%) |
| not_fixed | 10 (8%) | 7 (6%) | 5 (4%) | 7 (6%) |

![Failure categories](results/figures/failure_categories.png)

This changed how I read the results. The biggest single shift isn't in fixing ability, it's in `no_change`. A quarter of the base model's rollouts never wrote a file at all, they used up their 4 turns reading files or sending commands the environment didn't support. Training cut that from 32 to 9 (p = 0.0001). **Most of what training taught the model was to actually deliver its fix**, not to find better fixes.

The cost of that is more destructive rewrites. `broke_existing` went from 12 to 21 for both binary and leaky (p = 0.09). The model now writes the file more often, and sometimes it rewrites more than it should and breaks a function that was working. Leaky has the most broken imports and the most deleted functions (6 rollouts deleted a function entirely vs. 3 for base), which fits what it was rewarded for, since any change at all got full credit.

---

## Key Conclusions

1. **Training on 14 tasks for 40 steps improved held-out solve rate from 52.5% to 67.5%** with the binary reward. That's significant at the rollout level (p = 0.018) but not at the task level with only 6 held-out tasks.

2. **The improvement is mostly about behavior, not skill.** The trained model stops reading and starts writing. The share of rollouts where it never wrote a file dropped from 27% to 8%.

3. **Partial credit didn't help.** I expected fraction to match or beat binary. It came in lower (61.7% vs 67.5%), and it was the least effective at fixing the `no_change` problem (18 vs 9). Giving partial credit for a file that passes some tests might reward half-fixes that look like progress.

4. **The leaky reward got hacked, but less than expected.** It still improved over base on held-out tasks, because on these small tasks "write the file" and "fix the bug" overlap a lot. But it had the worst failure profile, with the most broken imports, the most deleted functions, and a training reward that kept climbing while real fixes didn't keep up.

5. **The three rewards can't be ranked statistically.** With 120 rollouts per model, the differences between binary, fraction, and leaky are within noise. The ablation shows a direction, not a proof.

---

## Limitations & Future Work

### Current Constraints

- **6 held-out tasks.** Enough to measure a change in solve rate, not enough to say it generalizes across bug types.
- **One seed per run.** Each reward was trained once. A different seed could reorder the three rewards.
- **40 training steps.** The curves were still going up at the end, so these are early results, not converged ones.
- **Small, self-written tasks.** Every task is a single file of a few functions. Real repositories have many files, imports between them, and much longer context.
- **No transcripts in the evaluation results.** The evaluation saved patches and test output but not the full conversations, so the failure analysis can say what went wrong but not always why.

### Next Steps

1. **More held-out tasks** so a task-level test has enough power to mean something.
2. **Multiple seeds per reward** to separate the reward effect from run-to-run noise.
3. **A penalty for breaking passing tests** in the reward, since `broke_existing` was the main side effect of training.
4. **Longer training** to see whether the gains keep growing or level off.
5. **Bigger, multi-file tasks** closer to real repositories.

---

## How to Run

### Setup

```bash
git clone https://github.com/nitya-balaji/swe-rl-agent.git
cd swe-rl-agent
pip install -r requirements.txt
```

Training and evaluation need a GPU (all runs here used a single 16 GB T4 on Kaggle). The tests, task validation, failure analysis, and plots run on CPU.

The exact notebooks used for every run are in `notebooks/` (one per training run plus the evaluation). On Kaggle, two extra setup lines are needed before loading the model.

```python
import os
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"   # set before torch starts, helps avoid running out of memory
```

```bash
pip uninstall -y torchao    # Kaggle's preinstalled torchao makes peft crash
```

### Check Everything Works (CPU)

```bash
python -m pytest              # unit tests for the env, harness, grader, GRPO math, training, evaluation
python validate_tasks.py      # checks all 20 tasks are well-formed and solvable
```

### Train (GPU)

```python
from qwen_model import QwenModel
from train import tasks_in_split, train

qwen = QwenModel()
train_tasks = tasks_in_split("train")   # the 14 training tasks
train(qwen, "runs/main_binary", {"tasks": train_tasks, "steps": 40, "reward": "binary"})   # or "fraction" / "leaky"
```

Checkpoints are written to `runs/<run_name>/` every 5 steps, along with a `log.jsonl` with every step's rewards, solve rate, loss, and patches. Running `train` again on the same folder resumes from the last checkpoint.

### Evaluate (GPU)

Start from a fresh `QwenModel` (restart the session after training), evaluate the base model, then load a trained adapter and evaluate again.

```python
from qwen_model import QwenModel
from evaluate import evaluate, load_trained, save_results
from train import tasks_in_split

qwen = QwenModel()
heldout = tasks_in_split("heldout")   # the 6 held-out tasks

base = evaluate(qwen, heldout, 20, label="base", seed=1)
save_results("results/heldout/heldout_base.json", base)

load_trained(qwen, "runs/main_binary")
trained = evaluate(qwen, heldout, 20, label="trained_binary", seed=1)
save_results("results/heldout/heldout_trained_binary.json", trained)
```

### Analysis & Figures (CPU)

```bash
python failure_analysis.py    # writes results/failure_analysis.md and results/failure_examples.md
python make_plots.py          # writes the figures in results/figures/
```

### Repository Layout

```
tasks/                  20 bug-fix tasks (buggy code, issue, hidden tests, metadata)
mock_env.py             in-memory file system with ls / cat / cat > commands
harness.py              prompts, command parsing, and the rollout loop
qwen_model.py           model wrapper that returns text plus the exact token IDs
grader.py               runs the hidden tests and computes the three rewards
grpo.py                 log probs, advantages, LoRA setup, and the GRPO update
train.py                training loop with logging, checkpoints, and resume
evaluate.py             held-out evaluation with Wilson confidence intervals
validate_tasks.py       sanity checks for every task
failure_analysis.py     categorizes every held-out rollout
make_plots.py           figures for this README
notebooks/              the Kaggle notebooks used for training and evaluation
results/                evaluation JSONs, training logs, reports, and figures
tests/                  unit tests
```

---

## Tech Stack

- **Python**
- **PyTorch**
- **Hugging Face**
- **PEFT** (LoRA adapter)
- **pytest** (unit tests and grading the model's fixes for the reward)
- **matplotlib**
- **Kaggle** (T4 GPU for training and evaluation)