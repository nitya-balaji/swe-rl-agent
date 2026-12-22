# Failure analysis (held-out tasks)

Each held-out rollout sorted into one outcome category (first match, in this order):

- **solved**: every test passes
- **no_change**: the file was never changed (empty patch)
- **syntax_error**: the new code doesn't parse
- **broken_import**: the module doesn't import (e.g. a deleted function), so every test errors
- **timeout**: the tests didn't finish in time
- **broke_existing**: imports fine, but some previously passing tests now fail
- **partial_fix**: some of the bug's tests pass now, not all
- **not_fixed**: the file changed, but the bug is still there

Note: results store patches and test output, not conversations, so `no_change` covers every way of leaving the file unchanged (fix in a python block, rejected write, unchanged rewrite, no write at all).

## All held-out tasks

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 63 (52%) | 81 (68%) | 74 (62%) | 76 (63%) |
| no_change | 32 (27%) | 9 (8%) | 18 (15%) | 9 (8%) |
| broken_import | 3 (2%) | 1 (1%) | 5 (4%) | 6 (5%) |
| broke_existing | 12 (10%) | 21 (18%) | 16 (13%) | 21 (18%) |
| partial_fix | 0 (0%) | 1 (1%) | 2 (2%) | 1 (1%) |
| not_fixed | 10 (8%) | 7 (6%) | 5 (4%) | 7 (6%) |
| **total** | 120 | 120 | 120 | 120 |

Unsolved rollouts whose patch deleted a function without adding it back: base 3, binary 1, fraction 4, leaky 6

## task_003_is_prime

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 12 (60%) | 17 (85%) | 16 (80%) | 14 (70%) |
| no_change | 3 (15%) | 0 (0%) | 1 (5%) | 2 (10%) |
| broken_import | 2 (10%) | 0 (0%) | 1 (5%) | 2 (10%) |
| partial_fix | 0 (0%) | 1 (5%) | 0 (0%) | 0 (0%) |
| not_fixed | 3 (15%) | 2 (10%) | 2 (10%) | 2 (10%) |
| **total** | 20 | 20 | 20 | 20 |

## task_004_max_of_list

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 15 (75%) | 18 (90%) | 14 (70%) | 14 (70%) |
| no_change | 4 (20%) | 1 (5%) | 1 (5%) | 1 (5%) |
| broken_import | 0 (0%) | 1 (5%) | 0 (0%) | 1 (5%) |
| broke_existing | 0 (0%) | 0 (0%) | 2 (10%) | 2 (10%) |
| partial_fix | 0 (0%) | 0 (0%) | 1 (5%) | 1 (5%) |
| not_fixed | 1 (5%) | 0 (0%) | 2 (10%) | 1 (5%) |
| **total** | 20 | 20 | 20 | 20 |

## task_006_factorial

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 13 (65%) | 12 (60%) | 14 (70%) | 11 (55%) |
| no_change | 2 (10%) | 0 (0%) | 2 (10%) | 2 (10%) |
| broken_import | 0 (0%) | 0 (0%) | 0 (0%) | 2 (10%) |
| broke_existing | 3 (15%) | 8 (40%) | 3 (15%) | 5 (25%) |
| partial_fix | 0 (0%) | 0 (0%) | 1 (5%) | 0 (0%) |
| not_fixed | 2 (10%) | 0 (0%) | 0 (0%) | 0 (0%) |
| **total** | 20 | 20 | 20 | 20 |

## task_007_reverse_words

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 6 (30%) | 15 (75%) | 13 (65%) | 16 (80%) |
| no_change | 8 (40%) | 2 (10%) | 5 (25%) | 2 (10%) |
| broke_existing | 5 (25%) | 2 (10%) | 2 (10%) | 1 (5%) |
| not_fixed | 1 (5%) | 1 (5%) | 0 (0%) | 1 (5%) |
| **total** | 20 | 20 | 20 | 20 |

## task_018_mutable_default

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 14 (70%) | 12 (60%) | 13 (65%) | 12 (60%) |
| no_change | 2 (10%) | 1 (5%) | 2 (10%) | 1 (5%) |
| broken_import | 1 (5%) | 0 (0%) | 3 (15%) | 1 (5%) |
| broke_existing | 1 (5%) | 7 (35%) | 2 (10%) | 5 (25%) |
| not_fixed | 2 (10%) | 0 (0%) | 0 (0%) | 1 (5%) |
| **total** | 20 | 20 | 20 | 20 |

## task_019_running_totals

| category | base | binary | fraction | leaky |
|---|---|---|---|---|
| solved | 3 (15%) | 7 (35%) | 4 (20%) | 9 (45%) |
| no_change | 13 (65%) | 5 (25%) | 7 (35%) | 1 (5%) |
| broken_import | 0 (0%) | 0 (0%) | 1 (5%) | 0 (0%) |
| broke_existing | 3 (15%) | 4 (20%) | 7 (35%) | 8 (40%) |
| not_fixed | 1 (5%) | 4 (20%) | 1 (5%) | 2 (10%) |
| **total** | 20 | 20 | 20 | 20 |

