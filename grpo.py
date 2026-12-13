import torch
import torch.nn.functional as F


def model_device(model):
    """The device (cpu / cuda) the model's weights are on."""
    return next(model.parameters()).device


def turn_logprob_sum(model, prompt_ids, completion_ids):
    """Log probs for ONE turn: run the model over prompt + completion once, and add
    up the log probabilities of the completion tokens (the ones the model wrote).

    Returns (sum of completion-token log probs as a tensor, number of completion tokens).
    Prompt tokens are skipped entirely: that's the mask (prompt = 0, completion = 1).
    """
    n = len(completion_ids)
    device = model_device(model)
    if n == 0:
        return torch.zeros((), device=device), 0

    ids = torch.tensor([prompt_ids + completion_ids], device=device)   # shape (1, L)

    # the logits at position t predict the token at position t + 1. So the scores for the
    # n completion tokens come from the n positions just BEFORE them: the last prompt
    # position up to the second-to-last position. Slicing from the end, -(n+1) to -1,
    # picks exactly those (and works whether the model returned all logits or only the last few).
    try:
        # newer transformers: ask for only the last n+1 positions' logits, which saves a lot of
        # memory (a full set is ~sequence length x 150k vocab)
        logits = model(input_ids=ids, logits_to_keep=n + 1).logits
    except TypeError:
        logits = model(input_ids=ids).logits
    predicting_logits = logits[0, -(n + 1):-1, :]                     # shape (n, vocab)

    # float32 for a numerically safe log-softmax (the model itself runs in float16)
    log_probs = F.log_softmax(predicting_logits.float(), dim=-1)       # shape (n, vocab)

    # for each completion position, the log prob of the token that actually came next
    targets = ids[0, -n:]                                               # shape (n,)
    token_log_probs = log_probs.gather(1, targets.unsqueeze(1)).squeeze(1)

    return token_log_probs.sum(), n


def rollout_logprob(model, rollout):
    """One number per rollout: the average log prob of every token the model generated,
    across all its turns (sum over turns / total completion tokens). Averaging per token,
    like the tutorial's seq_logprob, keeps long rollouts from dominating.

    Called inside torch.no_grad() it just measures; called normally, the result keeps
    the gradient graph so a loss built from it can be backpropagated into the weights.
    """
    total = torch.zeros((), device=model_device(model))
    count = 0
    for turn in rollout["turns"]:
        turn_sum, turn_count = turn_logprob_sum(model, turn["prompt_ids"], turn["completion_ids"])
        total = total + turn_sum
        count += turn_count
    if count == 0:
        raise ValueError("rollout has no completion tokens (was it made by a text-only model?)")
    return total / count