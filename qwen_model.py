import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    StoppingCriteria,
    StoppingCriteriaList,
)

from harness import command_is_complete

MODEL_NAME = "Qwen/Qwen2.5-Coder-1.5B-Instruct"


#stops generate() once the reply has one complete command, so the tokens we train on are exactly what was generated
class StopAfterFirstCommand(StoppingCriteria):
    def __init__(self, tokenizer, prompt_length):
        self.tokenizer = tokenizer
        self.prompt_length = prompt_length #so we only look at the reply, not the prompt

    def __call__(self, input_ids, scores, **kwargs):
        new_ids = input_ids[0, self.prompt_length:]
        reply_so_far = self.tokenizer.decode(new_ids, skip_special_tokens=True)
        done = command_is_complete(reply_so_far)
        return torch.tensor([done], device=input_ids.device) #newer transformers want a tensor here


#returns the reply text + the exact token ids (needed for training)
class QwenModel:
    def __init__(self, model_name=MODEL_NAME, temperature=0.8, max_new_tokens=512):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if self.device == "cuda" else torch.float32 #T4 doesn't support bfloat16

        #load once here (slow)
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=dtype)
        self.model.to(self.device)
        self.model.eval()

        self.temperature = temperature
        self.max_new_tokens = max_new_tokens

    def __call__(self, messages):
        prompt_text = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(prompt_text, return_tensors="pt").to(self.device)
        prompt_length = inputs["input_ids"].shape[1]

        stopping = StoppingCriteriaList([StopAfterFirstCommand(self.tokenizer, prompt_length)])

        with torch.no_grad():
            output_ids = self.model.generate(
                **inputs,
                max_new_tokens=self.max_new_tokens,
                do_sample=True, #sampling so the 8 rollouts aren't identical
                temperature=self.temperature,
                pad_token_id=self.tokenizer.eos_token_id,
                stopping_criteria=stopping,
            )

        new_ids = output_ids[0][prompt_length:] #generate() returns prompt + reply, keep only the reply

        return {
            "text": self.tokenizer.decode(new_ids, skip_special_tokens=True),
            "prompt_ids": inputs["input_ids"][0].tolist(), #mask 0 (not trained on)
            "completion_ids": new_ids.tolist(), #mask 1 (trained on)
        }


if __name__ == "__main__":
    #quick manual check -> one rollout with the real model on task_001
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