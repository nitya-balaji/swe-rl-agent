import statistics

import torch
import torch.nn.functional as F


def model_device(model):
    return next(model.parameters()).device


#sum of log probs of the completion tokens for one turn, plus how many there were
def turn_logprob_sum(model, prompt_ids, completion_ids):
    n = len(completion_ids)
    device = model_device(model)
    if n == 0:
        return torch.zeros((), device=device), 0

    ids = torch.tensor([prompt_ids + completion_ids], device=device)

    #logits_to_keep only computes the last n+1 positions (saves memory), older versions don't have it
    try:
        logits = model(input_ids=ids, logits_to_keep=n + 1, use_cache=False).logits
    except TypeError:
        logits = model(input_ids=ids, use_cache=False).logits
    predicting_logits = logits[0, -(n + 1):-1, :] #logits at position i predict token i+1, hence the shift

    log_probs = F.log_softmax(predicting_logits.float(), dim=-1) #float32 for stability

    targets = ids[0, -n:]
    token_log_probs = log_probs.gather(1, targets.unsqueeze(1)).squeeze(1)

    return token_log_probs.sum(), n


def rollout_logprob(model, rollout):
    total = torch.zeros((), device=model_device(model))
    count = 0
    for turn in rollout["turns"]:
        turn_sum, turn_count = turn_logprob_sum(model, turn["prompt_ids"], turn["completion_ids"])
        total = total + turn_sum
        count += turn_count
    if count == 0:
        raise ValueError("rollout has no completion tokens (was it made by a text-only model?)")
    return total / count #average per token so long rollouts don't dominate


def compute_advantages(rewards, eps=1e-6):
    mean = statistics.fmean(rewards)
    std = statistics.pstdev(rewards)
    #all rewards equal -> nothing to learn from this group
    if std < eps:
        return [0.0 for _ in rewards]
    return [(r - mean) / std for r in rewards]


def add_lora(model, r=8, alpha=16, target_modules=("q_proj", "k_proj", "v_proj", "o_proj")):
    from peft import LoraConfig, get_peft_model

    config = LoraConfig(
        r=r,
        lora_alpha=alpha,
        target_modules=list(target_modules),
        lora_dropout=0.0,
        task_type="CAUSAL_LM",
    )
    peft_model = get_peft_model(model, config)
    peft_model.print_trainable_parameters()
    return peft_model


def enable_memory_saving(peft_model):
    #gradient checkpointing (without it the T4 ran out of memory at step 16)
    peft_model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    peft_model.enable_input_require_grads()


def grpo_step(model, rollouts, advantages, optimizer):
    group_size = len(rollouts)
    was_training = model.training
    model.train() #checkpointing only works in train mode
    optimizer.zero_grad()
    total_loss = 0.0

    try:
        for rollout, advantage in zip(rollouts, advantages):
            if advantage == 0:
                continue
            count = sum(len(t["completion_ids"]) for t in rollout["turns"])
            #backward one turn at a time so only one turn's activations are in memory
            for turn in rollout["turns"]:
                turn_sum, _ = turn_logprob_sum(model, turn["prompt_ids"], turn["completion_ids"])
                turn_loss = -(advantage / (group_size * count)) * turn_sum
                turn_loss.backward()
                total_loss += turn_loss.item()
                del turn_sum, turn_loss

        optimizer.step()
    finally:
        model.train(was_training) #put it back to whatever mode it was in

    return total_loss