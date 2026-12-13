from types import SimpleNamespace

import pytest

# these tests need PyTorch: they run on Colab, and are skipped where torch isn't installed
torch = pytest.importorskip("torch")

from grpo import rollout_logprob, turn_logprob_sum  # noqa: E402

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