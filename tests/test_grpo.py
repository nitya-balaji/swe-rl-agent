from types import SimpleNamespace

import pytest

# these tests need PyTorch: they run on Colab, and are skipped where torch isn't installed
torch = pytest.importorskip("torch")

from grpo import (  # noqa: E402
    compute_advantages,
    grpo_step,
    rollout_logprob,
    turn_logprob_sum,
)

VOCAB = 10


class TinyLM(torch.nn.Module):
    """A tiny stand-in for a language model: each position's next-token scores depend
    on the current token. Random weights, so every token gets a different distribution,
    which makes an off-by-one in the slicing show up as wrong numbers."""

    def __init__(self):
        super().__init__()
        torch.manual_seed(0)
        self.embed = torch.nn.Embedding(VOCAB, 16)
        self.out = torch.nn.Linear(16, VOCAB)

    def forward(self, input_ids, **kwargs):          # **kwargs: ignores logits_to_keep
        return SimpleNamespace(logits=self.out(self.embed(input_ids)))


def slow_reference(model, prompt_ids, completion_ids):
    """Obviously-correct version: for each completion token, run the model on everything
    before it, and take the log prob of that token from the LAST position's scores."""
    total = 0.0
    sequence = list(prompt_ids)
    for token in completion_ids:
        logits = model(input_ids=torch.tensor([sequence])).logits[0, -1]
        total += torch.log_softmax(logits.float(), dim=-1)[token].item()
        sequence.append(token)
    return total


# ---------- step C: log probs ----------

def test_matches_slow_reference():
    model = TinyLM()
    prompt, completion = [1, 2, 3, 4], [5, 6, 7]
    fast_sum, count = turn_logprob_sum(model, prompt, completion)
    assert count == 3
    assert fast_sum.item() == pytest.approx(slow_reference(model, prompt, completion), abs=1e-5)


def test_rollout_logprob_averages_over_all_turns():
    model = TinyLM()
    turns = [
        {"prompt_ids": [1, 2], "completion_ids": [3, 4]},
        {"prompt_ids": [1, 2, 3, 4, 9], "completion_ids": [5, 6, 7]},
    ]
    expected = (
        slow_reference(model, [1, 2], [3, 4])
        + slow_reference(model, [1, 2, 3, 4, 9], [5, 6, 7])
    ) / 5   # 5 completion tokens in total
    assert rollout_logprob(model, {"turns": turns}).item() == pytest.approx(expected, abs=1e-5)


def test_logprob_is_negative():
    model = TinyLM()
    lp = rollout_logprob(model, {"turns": [{"prompt_ids": [1, 2], "completion_ids": [3]}]})
    assert lp.item() < 0


def test_logprob_is_repeatable():
    model = TinyLM()
    rollout = {"turns": [{"prompt_ids": [1, 2, 3], "completion_ids": [4, 5]}]}
    assert rollout_logprob(model, rollout).item() == rollout_logprob(model, rollout).item()


def test_gradients_reach_the_weights():
    model = TinyLM()
    rollout = {"turns": [{"prompt_ids": [1, 2, 3], "completion_ids": [4, 5]}]}
    rollout_logprob(model, rollout).backward()
    assert model.out.weight.grad is not None
    assert model.out.weight.grad.abs().sum() > 0


def test_empty_completion_counts_nothing():
    model = TinyLM()
    turn_sum, count = turn_logprob_sum(model, [1, 2, 3], [])
    assert count == 0
    assert turn_sum.item() == 0.0


# ---------- step D: advantages ----------

def test_advantages_one_success_in_four():
    # mean 0.25, population std ~0.433
    advantages = compute_advantages([1.0, 0.0, 0.0, 0.0])
    assert advantages[0] == pytest.approx(1.732, abs=1e-3)
    assert advantages[1] == pytest.approx(-0.577, abs=1e-3)


def test_advantages_sum_to_zero():
    assert sum(compute_advantages([1.0, 0.0, 1.0, 0.5, 0.0])) == pytest.approx(0.0, abs=1e-9)


def test_equal_rewards_give_zero_advantages():
    assert compute_advantages([1.0, 1.0, 1.0]) == [0.0, 0.0, 0.0]
    assert compute_advantages([0.0, 0.0]) == [0.0, 0.0]


# ---------- step E: one update ----------

GOOD = {"turns": [{"prompt_ids": [1, 2], "completion_ids": [3, 4]}]}
BAD = {"turns": [{"prompt_ids": [1, 2], "completion_ids": [8, 9]}]}


def test_update_raises_good_and_lowers_bad():
    model = TinyLM()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.5)
    rollouts = [GOOD, BAD]
    advantages = compute_advantages([1.0, 0.0])   # +1 for GOOD, -1 for BAD

    with torch.no_grad():
        before = [rollout_logprob(model, r).item() for r in rollouts]
    grpo_step(model, rollouts, advantages, optimizer)
    with torch.no_grad():
        after = [rollout_logprob(model, r).item() for r in rollouts]

    assert after[0] > before[0]   # positive advantage: more likely
    assert after[1] < before[1]   # negative advantage: less likely


def test_zero_advantages_change_nothing():
    model = TinyLM()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.5)
    weights_before = model.out.weight.detach().clone()
    grpo_step(model, [GOOD, BAD], [0.0, 0.0], optimizer)
    assert torch.equal(model.out.weight, weights_before)