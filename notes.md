# Project notes

## Design decisions

- **Tasks:** one small Python file per task, standard library only, at least two functions.
  Hidden tests (FAIL_TO_PASS + PASS_TO_PASS) import the module by bare name and are never
  visible to the agent. Checked by `validate_tasks.py`.
- **Environment (`MockEnv`):** files held in memory; commands `ls`, `cat <file>`,
  `cat > <file> <<'EOF' ... EOF`. Creating new files is blocked (tasks only need edits, the
  error helps the model fix typos, and it closes a reward-hacking route such as a
  `conftest.py`). Appending with `>>` is rejected. Error messages put the error first and
  list the available commands.
- **Model:** started with Qwen2.5-Coder-0.5B-Instruct, but it couldn't follow the multi-turn
  command format (0/10 patches after several prompt fixes). Switched to
  **Qwen2.5-Coder-1.5B-Instruct**. Sampling temperature 0.8, max 512 new tokens,
  MAX_TURNS = 4.
- **Harness:** system prompt plus a few-shot example given as real chat messages; the parser
  accepts bash/sh/shell/untagged fences and bare commands, and skips python blocks;
  generation stops as soon as the first command is complete. Prompt and harness are
  **frozen** from 2026-12-13 onward.
- **Training records:** per-turn prompt_ids (mask 0) and completion_ids (mask 1), taken
  straight from generation, with no re-tokenization.
- **Grader:** final files plus hidden tests in a fresh temp folder, pytest in a subprocess,
  30 s timeout, JUnit XML report. Anything not reported as passing counts as failed (so a
  broken import scores 0 on every test).
- **Rewards:**
  - binary: 1 only if every test passes
  - fraction: share of tests passing; **an empty patch scores 0** (otherwise doing nothing
    already earns the PASS_TO_PASS share, 5/7 on task_001). Known weakness: a cosmetic edit
    that fixes nothing still earns the PASS_TO_PASS share (0.71 on task_001).
  - leaky: 1 for any non-empty patch (the "wrote a file" proxy)
- **GRPO:** REINFORCE with a group baseline, advantage = (r - mean) / std, all zeros when the
  rewards are equal (that step is skipped). LoRA r=8, alpha=16 on q/k/v/o (2.18M trainable
  parameters, 0.14% of 1.5B), AdamW, lr 1e-4. Every training run starts from the same base
  model with a fresh (empty) adapter.
- **Memory (from 2026-12-19):** gradient checkpointing during the update (identical
  gradients, slower update), backward() one turn at a time, `torch.cuda.empty_cache()`
  after every step, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`.
- **Task schedule:** each training run shuffles the train tasks with the run's seed, goes
  through them, reshuffles and repeats, so every task is visited about equally often and all
  runs with the same seed see the same tasks in the same order.
- **Task set:** 20 tasks (task_001 written by hand, 002-020 added 2026-12-18), 13 bug
  categories, 2 two-bug tasks (016, 017) for partial credit, 7 with a hint in the source.

## Compute and where results live

- Colab free tier (T4) until 2026-12-18, when its GPU usage limit was reached.
- **Kaggle** (GPU T4 x2, only one GPU used) from 2026-12-19, running in the background with
  "Save & Run All". Kaggle needs `pip uninstall torchao` before training: its old torchao
  0.10.0 makes peft raise an ImportError when attaching LoRA (on Colab it was only a warning).
  Library versions on Kaggle may differ slightly from Colab's.
- **Google Drive** (`MyDrive/swe-rl-agent/`): runs/overfit_task001 (task_001 run, adapter,
  eval_base.json, eval_trained.json), base_all_tasks.json (base measurement on all 20 tasks),
  runs/main_binary (abandoned Colab attempt, not used).
- **Kaggle notebook `swe-rl-agent`** (latest version's output, `runs/main_binary`): the main
  binary-reward run (log.jsonl with 40 steps, config.json, step-40 checkpoint/adapter).
  Don't delete this notebook or its versions.
- **Kaggle notebook `swe-rl-agent-eval`:** held-out evaluations (output folder `eval/`).

## Results log

- **2026-12-12** Base 1.5B on task_001 during development: 21/40 solved (52%) across four
  batches of 10 (5, 6, 6, 4 — batch-to-batch noise).
- **2026-12-13** One GRPO step check (group of 8, rewards 5x1 / 3x0): every rollout's
  log prob moved in the direction of its advantage.
- **2026-12-18** Overfit run on task_001 only: 30 steps, group 8, binary reward, lr 1e-4.
  Solve rate 62% (steps 1-10) -> 91% (steps 21-30); 7 of 30 steps skipped (all 8 solved).
  About 3.4 min per step. Run folder: runs/overfit_task001 on Drive.
- **2026-12-18** Evaluation on task_001 (20 rollouts each, seed 1):
  base 9/20 = 45% (95% CI 26-66%), trained 19/20 = 95% (95% CI 76-99%).
  Non-overlapping intervals, but this is the training task: it shows the pipeline learns,
  not that the model generalizes.
- **2026-12-18** Base 1.5B on all 20 tasks (10 rollouts each, seeds 100+i): 87/200 = 43.5%.
  Per task from 0/10 (015, 017) to 9/10 (002, 004). Difficulty guesses were poor predictors
  (reverse_words "easy" 1/10; flatten "hard" 7/10). Results: base_all_tasks.json on Drive.
- **2026-12-18** main_binary started on Colab; stopped at step 13 when Colab's GPU limit was
  reached. Abandoned (runs/main_binary on Drive is not used).
- **2026-12-19** main_binary restarted from step 0 on Kaggle. Version 1 failed before training
  (torchao ImportError, fixed). Version 2 ran steps 1-15 (checkpoint at step 15), then ran
  out of GPU memory at step 16 (task_020, long turns). Fixed with the memory changes above.
- **2026-12-19** main_binary complete on Kaggle (version 3, resumed at step 15; steps 16-40 ran
  without memory errors; about 3.5 min per step). Training-time solve rate per round:
  37% (round 1, 41/112), 38% (round 2, 43/112), 45% (round 3, 43/96); first vs last visit
  per task 41/112 -> 50/112 (biggest gains on 013, 016, 009, 012). 015 and 017 at 0/8 after
  round 1 (5 of the 7 skipped steps were these two). Noisy (8 samples per visit): the
  held-out evaluation is the real test.
- **2026-12-19** Held-out evaluation, main_binary vs base (20 rollouts per task, seed 1,
  Kaggle notebook swe-rl-agent-eval, output eval/):
  base 63/120 = 52.5% -> trained 81/120 = 67.5% (+15 points; two-proportion test p = 0.018).
  Per task (base -> trained, /20): 003 12->17, 004 15->18, 006 13->12, 007 6->15,
  018 14->12, 019 3->7. Task-level test (6 tasks): p = 0.16. Without 007: 57/100 -> 66/100
  (p = 0.19). Gain is real for these tasks but uneven; only 007 has non-overlapping intervals.
  Base rates here differ from the 10-rollout measurement (e.g. 003 80% -> 60%, 007 10% -> 30%):
  normal noise; mean 50% vs 52%.
- **2026-12-19/20** Ablation runs complete on Kaggle (notebooks swe-rl-agent-fraction and
  swe-rl-agent-leaky; torch 2.11.0+cu130, transformers 5.20.2, peft 0.21.2; ran one after
  the other). Training-time solve rate (rounds 1/2/3, overall):
  binary 37/38/45% (40%, 7 skipped), fraction 42/43/49% (44%, 2 skipped),
  leaky 36/49/54% (46%, 12 skipped).
  Fraction: denser signal; 015 and 017 produced real updates (group rewards 0.29-0.69 with
  0-1/8 solved). Leaky: training reward 0.72 -> 0.90 vs solve rate 54% in round 3; 11 steps
  with every rollout rewarded but some unsolved (e.g. 017 step 30: reward 1.0, 1/8 solved;
  016/012: 4/8); 12 skipped steps -> no signal about correctness once every rollout writes.
  Leaky's solve rate also rose: rewarding "write something" fixes the not-writing failure
  mode. Held-out evaluation pending.
- **2026-12-20** Held-out evaluation of all three rewards (20 rollouts per task, seed 1,
  same base results; notebook swe-rl-agent-eval, output eval/):
  base 63/120 (52.5%); binary 81/120 (67.5%, +15, p=0.018); leaky 76/120 (63.3%, +11,
  p=0.089); fraction 74/120 (61.7%, +9, p=0.15).
  Between rewards: binary vs fraction p=0.34, binary vs leaky p=0.50, fraction vs leaky
  p=0.79 -> not distinguishable at this sample size (one run each).
  task_007 improved under all three (6 -> 15/13/16): points to a general habit (writing the
  fix with cat >) rather than reward-specific learning; leaky helps because rewarding
  "write something" trains that habit. Leaky's flaw is visible in training (reward 0.90 vs
  54% solved in round 3; 12 skipped steps) but not yet on held-out after 40 steps.
  Predictions: leaky reward rises fastest - confirmed; leaky held-out doesn't improve - not
  confirmed; fraction gives signal on hard tasks - confirmed in training, no held-out gain.
- **2026-12-21** Failure analysis (failure_analysis.py, reports in results/):
  no_change (file never changed) base 32/120 (27%) -> binary 9 (8%), leaky 9 (8%),
  fraction 18 (15%) (p=0.0001, 0.0001, 0.026): training mainly taught the model to deliver
  its fix; explains why leaky helped as much as binary. Side effect: broke_existing (other
  tests now fail) 12 -> 21 for binary and leaky (p=0.09), 16 for fraction; leaky had the
  most destructive rewrites (6 broken imports / 6 deleted functions vs 1 for binary; small
  counts). not_fixed stayed small (base 10, trained 5-7). Limitation: no transcripts saved,
  so no_change can't be split into its causes.
  
## Failure modes seen so far (for the failure analysis)

- writes the fix in a ```python block instead of using cat > (nothing changes)
- rewrites the file unchanged, then claims it fixed the bug
- deletes another function (binary_search) -> import error -> every test fails
- write missing its EOF marker (rejected, file unchanged)
- misdiagnoses the bug and "improves" a correct function
- tries unsupported commands (python, git, running tests)
- 0.5B only: copies the example's file name (greet.py), no code fences

## Held-out split

**Rule (written before measuring the base model on all tasks):**
1. Never held out: task_001 (prompt and harness were tuned on it) and the two-bug tasks
   016 and 017 (they stay in train so the fraction reward gets partial-credit signal).
2. Group the remaining tasks by the base model's solve rate (10 rollouts each):
   high (70%+), mid (30-70%), low (below 30%).
3. Pick 2 tasks per group, all from different bug categories, at random with seed 0
   among the eligible tasks. If a group has too few, take the missing pick from mid.
4. Every held-out category must also appear at least once in train.
Everything else is train (14 train / 6 held-out).

**Amendment (2026-12-18, before any training on the split):** the rule above could not
fill the low band: rules 3 and 4 together excluded every low task, because most categories
contain a single task (and the mid fallback was blocked the same way). Rule 4 is dropped
(categories are fine-grained labels for one-line logic bugs, so requiring a held-out
category to appear in train is too strict; held-out now tests generalization to new bug
types). The same procedure, seed 0, was rerun.

**Held-out tasks (6) — the test set:** task_003_is_prime (80%), task_004_max_of_list (90%),
task_006_factorial (50%), task_007_reverse_words (10%), task_018_mutable_default (50%),
task_019_running_totals (20%) — base solve rates from the 10-rollout measurement.
Mean base rate: held-out 50%, train 41%. Note: task_004 starts near the ceiling.
There is no separate validation set: decisions so far were made on task_001 and the base
measurement. Held-out results are not used to tune anything.

**Train tasks (14):** 001, 002, 005, 008, 009, 010, 011, 012, 013, 014, 015, 016, 017, 020.

## Ablation plan

Three runs on the 14 train tasks with identical settings (40 steps, group 8, lr 1e-4,
seed 0, same task schedule), differing only in the training reward:
binary (main_binary — also the main result; done 2026-12-19), fraction, leaky.
All three are compared on the 6 held-out tasks with the binary metric (solve rate), using
the same base evaluation (heldout_base.json) for all three.
Predictions (written before running the fraction and leaky runs): leaky's training reward
rises fastest while its held-out solve rate doesn't improve; fraction may reward cosmetic
edits, but may also give signal on the two-bug task 017, which binary never did (0/8 after
round 1).

## Ideas / to do

- a `submit` command so successful rollouts end early (faster training)
- 3 turns or groups of 6 if training is too slow (would need a new base measurement)
- `torch_dtype` -> `dtype` in qwen_model.py (deprecation warning)
- find what attached an adapter in Colab cell 5
- a Hugging Face token (HF_TOKEN) would silence the "unauthenticated requests" warning