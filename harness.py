from pathlib import Path

from mock_env import MockEnv

MAX_TURNS = 4

# code-block language tags we treat as shell commands ("" = a plain fence with no tag)
SHELL_TAGS = {"bash", "sh", "shell", ""}

# sent back when a reply has no shell block; it shows exactly what's expected
NO_COMMAND_MESSAGE = (
    "No command found. Put exactly one shell command in a bash code block, for example:\n"
    "```bash\nls\n```"
)

SYSTEM_PROMPT = f"""You are fixing a bug in an existing Python file. The bug report and the list of files are in the next message.

You work by running shell commands that read and edit the files. Do not write a new program: change the existing Python file so the bug is fixed.

Send ONE command per message, then stop. You will see its output in the next message, and only then send your next command. Do not plan several steps in one message, and do not guess what a file contains before you have read it.

Each message: one short sentence, then one bash block with one command.

Available commands:
- ls                      list the files
- cat <file>              show a file
- cat > <file> <<'EOF'    replace a file's ENTIRE contents with the lines up to EOF

Example on a made-up file. These are four separate messages, one after another:

(you)
Let me read the file.
```bash
cat greet.py
```

(output)
def greet(name):
    return "Hello," + name

(you)
The greeting is missing a space. I will rewrite the whole file with the fix.
```bash
cat > greet.py <<'EOF'
def greet(name):
    return "Hello, " + name
EOF
```

(output)
(no output)

Use the real file names from the file list, not greet.py.

Rules:
- Always read the file with cat first.
- A write replaces the whole file, so write the complete file, keeping every function, not just the changed line.
- Only these commands work. You cannot run code or tests, append with >>, or create new files.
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


def _first_shell_block(response):
    """Find the first shell code block (tagged bash, sh, shell, or no tag).
    Returns (command, position just after its closing fence), or (None, None).
    Blocks with another tag, like python, are skipped: they are code, not commands."""
    search_from = 0
    while True:
        # the next opening fence; none left means no command
        start = response.find("```", search_from)
        if start == -1:
            return None, None

        # the language tag is the rest of the fence's line, e.g. "bash" or ""
        line_end = response.find("\n", start)
        if line_end == -1:
            return None, None
        tag = response[start + 3:line_end].strip().lower()

        # the closing fence, searched for after the tag line
        end = response.find("```", line_end)
        if end == -1:
            return None, None  # block never closed (e.g. the reply was cut off)

        if tag in SHELL_TAGS:
            command = response[line_end:end].strip()
            return command, end + 3  # end + 3 = just past the closing ```

        # not a shell block (e.g. python): skip past it and look for the next one
        search_from = end + 3


def extract_command(response):
    """The command inside the first shell block, or None if there is none."""
    command, _ = _first_shell_block(response)
    return command


def truncate_after_first_command(reply):
    """Cut the reply off right after its first shell block, so anything the
    model wrote after it (imagined later turns, extra commands) is dropped.
    A reply with no shell block is returned unchanged."""
    _, block_end = _first_shell_block(reply)
    if block_end is None:
        return reply
    return reply[:block_end]


def run_rollout(task_path, model):
    env = MockEnv(task_path)                                  # a fresh env for this task
    messages = initial_messages(task_path, env.run("ls"))     # rules + issue + file list

    for turn in range(MAX_TURNS):
        # keep only up to the first command: the conversation should contain only
        # what actually ran, not turns the model imagined ahead of time
        reply = truncate_after_first_command(model(messages))
        messages.append({"role": "assistant", "content": reply})   # record the reply

        command = extract_command(reply)
        if command is None:                                    # no shell block in the reply
            output = NO_COMMAND_MESSAGE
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