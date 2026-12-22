from pathlib import Path

from mock_env import MockEnv

MAX_TURNS = 4

SHELL_TAGS = {"bash", "sh", "shell", ""} #"" covers plain ``` fences with no language

NO_COMMAND_MESSAGE = (
    "No command found. Put exactly one shell command in a bash code block, for example:\n"
    "```bash\nls\n```"
)

SYSTEM_PROMPT = f"""You are fixing a bug in an existing Python file. You work by running shell commands that read and edit the files. Do not write a new program: change the existing file so the bug is fixed.

Send ONE command per message, then stop. You will see its output in the next message, and only then send your next command. Each message: one short sentence, then one bash code block with one command.

Available commands:
- ls                      list the files
- cat <file>              show a file
- cat > <file> <<'EOF'    replace a file's ENTIRE contents with the lines up to EOF

Rules:
- Read a file with cat before editing it.
- A write replaces the whole file: write the complete file, keeping every function, not just the changed line.
- Only these commands work. You cannot run code or tests, use git, append with >>, or create new files.
- You have at most {MAX_TURNS} turns. The final state of the files is graded by hidden tests.

The first exchange below is an example on a made-up file. After it comes your real task."""


#made up example for the few-shot so the model sees one full read -> write exchange
_GREET_BUGGY = (
    'def greet(name):\n'
    '    return "Hello," + name\n'
    '\n'
    '\n'
    'def farewell(name):\n'
    '    return "Bye, " + name\n'
)
_GREET_FIXED = _GREET_BUGGY.replace('"Hello,"', '"Hello, "')

FEW_SHOT_MESSAGES = [
    {"role": "user", "content": (
        'greet() is missing a space: greet("Ann") returns "Hello,Ann" but should return "Hello, Ann".\n'
        "\n"
        "Files in the project:\n"
        "greet.py"
    )},
    {"role": "assistant", "content": "Let me read the file.\n```bash\ncat greet.py\n```"},
    {"role": "user", "content": _GREET_BUGGY},
    {"role": "assistant", "content": (
        "The string is missing a space after the comma. I will rewrite the whole file "
        "with the fix, keeping every function.\n"
        "```bash\n"
        "cat > greet.py <<'EOF'\n"
        f"{_GREET_FIXED}"
        "EOF\n"
        "```"
    )},
    {"role": "user", "content": "(no output)"},
]

TASK_START = 1 + len(FEW_SHOT_MESSAGES) + 1 #system prompt + few-shot + task message, the real conversation starts here


def initial_messages(task_path, file_listing):
    issue_text = (Path(task_path) / "issue.txt").read_text()
    task_message = (
        "Now the real task.\n\n"
        f"{issue_text.strip()}\n\n"
        f"Files in the project:\n{file_listing}"
    )
    return (
        [{"role": "system", "content": SYSTEM_PROMPT}]
        + FEW_SHOT_MESSAGES
        + [{"role": "user", "content": task_message}]
    )


#first bash/sh/plain code block in the reply (python blocks get skipped)
def _fenced_command(response):
    search_from = 0
    while True:
        start = response.find("```", search_from)
        if start == -1:
            return None, None

        line_end = response.find("\n", start)
        if line_end == -1:
            return None, None
        tag = response[start + 3:line_end].strip().lower()

        end = response.find("```", line_end)
        if end == -1:
            return None, None

        if tag in SHELL_TAGS:
            return response[line_end:end].strip(), end + 3

        search_from = end + 3


#command written without a code block (e.g. just ls)
def _bare_command(text, first_line, offset):
    newline = text.find("\n")

    if not first_line.startswith("cat >"):
        end = len(text) if newline == -1 else newline
        return first_line, offset + end

    marker = first_line.split("<<")[1].strip("'\" ") if "<<" in first_line else ""
    if marker:
        lines = text.splitlines(keepends=True)
        position = len(lines[0])
        for line in lines[1:]:
            position += len(line)
            if line.strip() == marker:
                return text[:position].strip(), offset + position

    return text.strip(), offset + len(text)


def _find_command(response):
    offset = len(response) - len(response.lstrip())
    text = response[offset:]
    newline = text.find("\n")
    first_line = (text if newline == -1 else text[:newline]).strip()

    if first_line == "ls" or first_line.startswith("cat "):
        return _bare_command(text, first_line, offset)
    return _fenced_command(response)


#used by qwen_model to stop generating once a full command is out
def command_is_complete(text):
    offset = len(text) - len(text.lstrip())
    body = text[offset:]
    newline = body.find("\n")
    first_line = (body if newline == -1 else body[:newline]).strip()

    if first_line == "ls" or first_line.startswith("cat "):
        if first_line.startswith("cat >"):
            marker = first_line.split("<<")[1].strip("'\" ") if "<<" in first_line else ""
            if not marker:
                return newline != -1
            return any(line.strip() == marker for line in body.splitlines()[1:])
        return newline != -1

    _, end = _fenced_command(text)
    return end is not None


def extract_command(response):
    command, _ = _find_command(response)
    return command


#anything after the first command gets cut off so the model can't keep going
def truncate_after_first_command(reply):
    _, end = _find_command(reply)
    if end is None:
        return reply
    return reply[:end]


def run_rollout(task_path, model):
    env = MockEnv(task_path)
    messages = initial_messages(task_path, env.run("ls"))
    turns = []

    for turn in range(MAX_TURNS):
        result = model(messages)
        if isinstance(result, dict): #real model returns a dict, scripted model returns plain text
            text = result["text"]
            turns.append({
                "prompt_ids": result["prompt_ids"],
                "completion_ids": result["completion_ids"],
            })
        else:
            text = result

        reply = truncate_after_first_command(text)
        messages.append({"role": "assistant", "content": reply})

        command = extract_command(reply)
        if command is None:
            output = NO_COMMAND_MESSAGE
        else:
            output = env.run(command)
            if output == "":
                output = "(no output)"

        messages.append({"role": "user", "content": output})

    return {
        "messages": messages,
        "patch": env.patch(),
        "files": dict(env.files),
        "turns": turns,
    }


if __name__ == "__main__":
    from scripted_model import scripted_model

    rollout = run_rollout("tasks/task_001_fibonacci", scripted_model)
    print(rollout["patch"])
    for m in rollout["messages"][TASK_START:]:
        print(m["role"], "->", m["content"].splitlines()[0] if m["content"] else "")