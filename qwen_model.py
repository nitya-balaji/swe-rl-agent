import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    StoppingCriteria,
    StoppingCriteriaList,
)

from harness import command_is_complete

MODEL_NAME = "Qwen/Qwen2.5-Coder-1.5B-Instruct"


class StopAfterFirstCommand(StoppingCriteria):
    """Asked by generate() after every new token: stop once the reply contains a
    complete first command. Then the tokens the model generated are exactly what
    the transcript keeps (nothing generated is cut off afterward), which matters
    when we train on those tokens."""

    def __init__(self, tokenizer, prompt_length):
        self.tokenizer = tokenizer
        self.prompt_length = prompt_length   # so we look at the reply only, not the prompt

    def __call__(self, input_ids, scores, **kwargs):
        new_ids = input_ids[0, self.prompt_length:]
        reply_so_far = self.tokenizer.decode(new_ids, skip_special_tokens=True)
        done = command_is_complete(reply_so_far)
        # one True/False per sequence in the batch (newer transformers expect a tensor)
        return torch.tensor([done], device=input_ids.device)


class QwenModel:
    """The real model. Call it with a list of messages; it returns a dict with
    the reply text plus the exact tokens it saw and generated (for training)."""

    def __init__(self, model_name=MODEL_NAME, temperature=0.8, max_new_tokens=512):
        # use the GPU if there is one (Colab); otherwise fall back to the CPU
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        # the T4 doesn't support bfloat16, so use float16 on GPU; CPUs need float32
        dtype = torch.float16 if self.device == "cuda" else torch.float32

        # load once, here, not on every call (loading is slow)
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=dtype)
        self.model.to(self.device)
        self.model.eval()

        self.temperature = temperature
        self.max_new_tokens = max_new_tokens

    def __call__(self, messages):
        # format the conversation the way Qwen was trained to read it, ending
        # with the cue for the assistant's turn (add_generation_prompt=True)
        prompt_text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(prompt_text, return_tensors="pt").to(self.device)
        prompt_length = inputs["input_ids"].shape[1]

        # stop as soon as the first command is complete
        stopping = StoppingCriteriaList([StopAfterFirstCommand(self.tokenizer, prompt_length)])

        # no_grad: we're only generating here, not training, so skip gradient bookkeeping
        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=True,                  # sampling, so rollouts differ (RL needs variety)
                temperature=self.temperature,
                pad_token_id=self.tokenizer.eos_token_id,
                stopping_criteria=stopping,
            )

        # generate() returns prompt + reply; keep only the newly generated tokens
        new_ids = output_ids[0][prompt_length:]

        return {
            "text": self.tokenizer.decode(new_ids, skip_special_tokens=True),
            # exact tokens the model was given this turn: mask 0 (not trained on).
            # .tolist() moves them off the GPU as plain Python lists, to save GPU memory
            "prompt_ids": inputs["input_ids"][0].tolist(),
            # exact tokens it generated, including an end-of-message token if it
            # produced one (deciding when to stop is a choice too): mask 1 (trained on)
            "completion_ids": new_ids.tolist(),
        }


if __name__ == "__main__":
    # quick manual check: one full rollout with the real model on task_001
    import time

    from harness import TASK_START, run_rollout

    model = QwenModel()
    start = time.time()
    rollout = run_rollout("tasks/task_001_fibonacci", model)
    print(f"rollout took {time.time() - start:.1f}s\n")

    print("PATCH:")
    print(rollout["patch"] or "(empty patch)")
    print("\nTURNS (token counts):")
    for i, turn in enumerate(rollout["turns"]):
        print(f"turn {i}: {len(turn['prompt_ids'])} prompt tokens, "
              f"{len(turn['completion_ids'])} completion tokens")
    print("\nCONVERSATION:")
    for m in rollout["messages"][TASK_START:]:
        print(f"--- {m['role']} ---")
        print(m["content"])