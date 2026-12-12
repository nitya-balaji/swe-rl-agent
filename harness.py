from pathlib import Path

from mock_env import MockEnv

MAX_TURNS = 4

SYSTEM_PROMPT = f"""You are fixing a bug in an existing Python file. The bug report and the list of files are in the next message.

You work by running shell commands that read and edit the files. Do not write a new program: change the existing Python file so the bug is fixed.

Each turn, write one short sentence, then exactly one bash block containing one command.

Available commands:
- ls                      list the files
- cat <file>              show a file
- cat > <file> <<'EOF'    replace a file's ENTIRE contents with the lines up to EOF

Example of a full fix, on a made-up file:

Turn 1:
Let me read the file.
```bash
cat greet.py
```

Turn 2:
The greeting is missing a space. I will rewrite the file with the fix.
```bash
cat > greet.py <<'EOF'
def greet(name):
    return "Hello, " + name
EOF
```

Rules:
- Always read the file with cat first.
- A write replaces the whole file, so write the complete file, keeping every function, not just the changed line.
- Only these commands work. You cannot run code or tests, and you cannot create new files.
- You have at most {MAX_TURNS} turns. The final state of the files is graded by hidden tests."""


def initial_messages(task_path, file_listing):
    """The starting conversation for one task: the rules, then that task's
    bug report with the list of files the agent can see."""
    issue_text = (Path(task_path) / "issue.txt").read_text()
    user_message = f"{issue_text.strip()}\n\nFiles in the project:\n{file_listing}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]


def extract_command(response):
    # find the opening fence; -1 means the reply has no bash block
    start = response.find("```bash")
    if start == -1:
        return None
    cmd_start = start + len("```bash")     # where the command itself begins
    end = response.find("```", cmd_start)  # the closing fence, searched for after the opening one
    if end == -1:
        return None
    # the command: text between the fences, without surrounding newlines
    return response[cmd_start:end].strip()


def run_rollout(task_path, model):
    env = MockEnv(task_path)                                  # a fresh env for this task
    messages = initial_messages(task_path, env.run("ls"))     # rules + issue + file list

    for turn in range(MAX_TURNS):
        reply = model(messages)
        messages.append({"role": "assistant", "content": reply})   # record the reply

        command = extract_command(reply)
        if command is None:                                    # no bash block in the reply
            output = "No command found. Reply with exactly one bash block."
        else:
            output = env.run(command)
            if output == "":
                output = "(no output)"

        messages.append({"role": "user", "content": output})       # record the output

    return {"messages": messages, "patch": env.patch()}


if __name__ == "__main__":
    from scripted_model import scripted_model

    rollout = run_rollout("tasks/task_001_fibonacci", scripted_model)
    print(rollout["patch"])
    for m in rollout["messages"]:
        print(m["role"], "->", m["content"].splitlines()[0] if m["content"] else "")