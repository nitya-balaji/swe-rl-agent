import statistics

import torch
import torch.nn.functional as F


def model_device(model):
    """The device (cpu / cuda) the model's weights are on."""
    return next(model.parameters()).device


# ---------- step C: log probs ----------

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
    # use_cache=False: no key/value cache is needed here (it's only for generating), so don't build one
    try:
        # newer transformers: ask for only the last n+1 positions' logits, which saves a lot of
        # memory (a full set is ~sequence length x 150k vocab)
        logits = model(input_ids=ids, logits_to_keep=n + 1, use_cache=False).logits
    except TypeError:
        logits = model(input_ids=ids, use_cache=False).logits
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


# ---------- step D: advantages ----------

def compute_advantages(rewards, eps=1e-6):
    """Group-relative advantages: (reward - group mean) / group standard deviation.

    Each rollout is judged against the others on the same task, so no critic network
    is needed. If every reward is the same (std ~ 0), all advantages are 0: that group
    has no signal, and the update will do nothing.
    """
    mean = statistics.fmean(rewards)
    std = statistics.pstdev(rewards)     # population std of this group
    if std < eps:
        return [0.0 for _ in rewards]
    return [(r - mean) / std for r in rewards]


# ---------- step E: LoRA and one update ----------

def add_lora(model, r=8, alpha=16, target_modules=("q_proj", "k_proj", "v_proj", "o_proj")):
    """Wrap a Hugging Face model with a LoRA adapter and freeze everything else.

    LoRA adds two small matrices to each target layer; only those are trained. The
    second matrix starts at zero, so right after this call the model behaves exactly
    as before. The adapter weights are kept in float32 even though the model is
    float16 (peft does this by default), so tiny updates aren't rounded away.
    """
    from peft import LoraConfig, get_peft_model   # imported here so the rest works without peft

    config = LoraConfig(
        r=r,                              # rank: size of the small matrices
        lora_alpha=alpha,                 # scaling of the adapter's contribution
        target_modules=list(target_modules),
        lora_dropout=0.0,                 # no dropout: keeps the before/after check deterministic
        task_type="CAUSAL_LM",
    )
    peft_model = get_peft_model(model, config)
    peft_model.print_trainable_parameters()
    return peft_model


def enable_memory_saving(peft_model):
    """Turn on gradient checkpointing: during the update, keep only some layers' activations
    and recompute the rest during backward(). Much less GPU memory for long sequences, at the
    cost of a slower update; the gradients are mathematically identical. Hugging Face only
    applies it while the model is in training mode, which grpo_step switches on for the update."""
    peft_model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    peft_model.enable_input_require_grads()


def grpo_step(model, rollouts, advantages, optimizer):
    """One GRPO update (REINFORCE with a group baseline, like the tutorial):

        loss = sum over rollouts of  -(A_i * lp_i) / G

    where A_i is rollout i's advantage, lp_i its average completion-token log prob,
    and G the group size. Minimizing it raises lp where A > 0 and lowers it where A < 0.

    To save GPU memory, backward() runs one turn at a time: lp_i = (sum over turns of
    turn_sum) / count_i, so each turn contributes -(A_i / (G * count_i)) * turn_sum, and
    gradients from all turns simply add up before the single optimizer step.
    Returns the loss value (a float, for logging).
    """
    group_size = len(rollouts)
    was_training = model.training
    model.train()     # training mode, so gradient checkpointing (if enabled) is active.
                      # Qwen and our LoRA have no dropout, so this changes no numbers
    optimizer.zero_grad()
    total_loss = 0.0

    try:
        for rollout, advantage in zip(rollouts, advantages):
            if advantage == 0:
                continue    # contributes nothing to the loss
            count = sum(len(t["completion_ids"]) for t in rollout["turns"])
            for turn in rollout["turns"]:
                turn_sum, _ = turn_logprob_sum(model, turn["prompt_ids"], turn["completion_ids"])
                turn_loss = -(advantage / (group_size * count)) * turn_sum
                turn_loss.backward()          # gradients accumulate across turns and rollouts
                total_loss += turn_loss.item()
                del turn_sum, turn_loss       # free this turn's tensors before the next one

        optimizer.step()                      # the only line that actually changes the weights
    finally:
        model.train(was_training)             # back to evaluation mode for generating rollouts

    return total_loss