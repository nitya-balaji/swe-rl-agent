import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_NAME = "Qwen/Qwen2.5-Coder-0.5B-Instruct"


class QwenModel:
    """The real model, in the same shape as scripted_model:
    call it with a list of messages and it returns a reply string."""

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

        # no_grad: we're only generating here, not training, so skip gradient bookkeeping
        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=True,                  # sampling, so rollouts differ (RL needs variety)
                temperature=self.temperature,
                pad_token_id=self.tokenizer.eos_token_id,
            )

        # generate() returns prompt + reply; keep only the newly generated tokens
        prompt_length = inputs["input_ids"].shape[1]
        new_ids = output_ids[0][prompt_length:]
        return self.tokenizer.decode(new_ids, skip_special_tokens=True)


if __name__ == "__main__":
    # quick manual check: one full rollout with the real model on task_001
    import time

    from harness import run_rollout

    model = QwenModel()
    start = time.time()
    rollout = run_rollout("tasks/task_001_fibonacci", model)
    print(f"rollout took {time.time() - start:.1f}s\n")

    print("PATCH:")
    print(rollout["patch"] or "(empty patch)")
    print("\nCONVERSATION:")
    for m in rollout["messages"][2:]:   # skip the system prompt and issue
        print(f"--- {m['role']} ---")
        print(m["content"][:500])       # first 500 characters, to keep it readable