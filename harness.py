from pathlib import Path
from mock_env import MockEnv

MAX_TURNS = 4

SYSTEM_PROMPT = f"""You are fixing a bug in a small Python project. The bug report is in the next message.

Each turn, write one short sentence about what you will do, then exactly one bash block:
```bash
<one command>
```

Available commands:
- ls                      list the files
- cat <file>              show a file
- cat > <file> <<'EOF'    replace a file's ENTIRE contents with the lines up to EOF

A write replaces the whole file, so always write the complete file, not just the changed line. Example:
```bash
cat > greet.py <<'EOF'
def greet(name):
    return "Hello, " + name
EOF
```

Rules:
- Read a file with cat before editing it.
- Only these commands work. You cannot run code or tests, and you cannot create new files.
- You have at most {MAX_TURNS} turns. The final state of the files is graded by hidden tests."""

# initial message sent to model
def initial_messages(task_path):
    """The starting conversation for one task: the rules, then that task's bug report."""
    issue_text = (Path(task_path) / "issue.txt").read_text()
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": issue_text},
    ]
# extract only the command from the model's response
def extract_command(response):
    # search from the beginning of the response and return the position where the opening fence starts
    start = response.find("```bash") 
    if start == -1:
        return None
    cmd_start = start + len("```bash") # find the position where the command itself begins
    end = response.find("```", cmd_start) # position of closing fence
    if end == -1:
        return None
    out = response[cmd_start:end].strip() # take the command itself and strip newlines on either side
    return out

# run the full rollout
def run_rollout(task_path, model):                     # take the model
    env = MockEnv(task_path)                           # a fresh env for this task
    messages = initial_messages(task_path)             # system prompt + issue text

    for turn in range(MAX_TURNS):                      
        reply = model(messages)
        messages.append({"role": "assistant", "content": reply})   # record the reply

        command = extract_command(reply)
        if command is None:                            # the parser returns None, not ""
            output = "No command found. Reply with exactly one bash block."  
        else:
            output = env.run(command)                  # keep the output
            if output == "": # e.g. when we have a successful write, output == ""
                output = "(no output)"

        messages.append({"role": "user", "content": output})       # record the output

    return {"messages": messages, "patch": env.patch()}            # return the rollout

if __name__ == "__main__":
    from scripted_model import scripted_model
    rollout = run_rollout("tasks/task_001_fibonacci", scripted_model)
    print(rollout["patch"])
    for m in rollout["messages"]:
        print(m["role"], "->", m["content"].splitlines()[0] if m["content"] else "")