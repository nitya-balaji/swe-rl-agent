from pathlib import Path

from harness import (
    MAX_TURNS,
    TASK_START,
    command_is_complete,
    extract_command,
    initial_messages,
    run_rollout,
    truncate_after_first_command,
)
from scripted_model import scripted_model

REPO_ROOT = Path(__file__).parent.parent
TASK = REPO_ROOT / "tasks" / "task_001_fibonacci"

FIXED_LINE = "    return fibonacci(n-1) + fibonacci(n-2)"


# ---------- starting conversation ----------

def test_initial_messages_structure():
    messages = initial_messages(TASK, "source_file.py")
    assert len(messages) == TASK_START
    assert messages[0]["role"] == "system"
    # the real task comes last, after the example
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"].startswith("Now the real task.")
    assert "source_file.py" in messages[-1]["content"]


def test_example_assistant_messages_use_fenced_commands():
    messages = initial_messages(TASK, "source_file.py")
    example_replies = [m for m in messages[:TASK_START] if m["role"] == "assistant"]
    assert len(example_replies) == 2
    for reply in example_replies:
        assert "```bash" in reply["content"]
        assert extract_command(reply["content"]) is not None


# ---------- parser: fenced blocks ----------

def test_extract_simple_command():
    reply = "Let me read the code.\n```bash\ncat source_file.py\n```"
    assert extract_command(reply) == "cat source_file.py"


def test_extract_multiline_heredoc():
    # the scripted model's second reply: build a conversation where it has taken one turn
    messages = initial_messages(TASK, "source_file.py") + [
        {"role": "assistant", "content": "first turn"},
        {"role": "user", "content": "output"},
    ]
    command = extract_command(scripted_model(messages))
    assert command.startswith("cat > source_file.py <<'EOF'")
    assert command.endswith("EOF")
    assert FIXED_LINE in command


def test_extract_no_block_returns_none():
    assert extract_command("I'm done.") is None


def test_extract_takes_first_of_two_blocks():
    reply = "First:\n```bash\nls\n```\nThen:\n```bash\ncat source_file.py\n```"
    assert extract_command(reply) == "ls"


def test_extract_unclosed_block_returns_none():
    reply = "Fixing it.\n```bash\ncat > source_file.py <<'EOF'\ndef fib"
    assert extract_command(reply) is None


# ---------- parser: other fence styles ----------

def test_extract_plain_fence_without_tag():
    # what the 0.5B model wrote in an earlier Colab run: a fence with no language tag
    assert extract_command("```\nls\n```") == "ls"


def test_extract_sh_fence():
    assert extract_command("Reading it.\n```sh\ncat source_file.py\n```") == "cat source_file.py"


def test_extract_tag_is_case_insensitive():
    assert extract_command("```Bash\nls\n```") == "ls"


def test_extract_skips_python_block():
    reply = "Here is the fix:\n```python\ndef f(): pass\n```\nNow:\n```bash\nls\n```"
    assert extract_command(reply) == "ls"


def test_extract_only_python_block_returns_none():
    # what the 0.5B model wrote in turn 1 of an earlier Colab run: code, not a command
    assert extract_command("Fixed version:\n```python\ndef fibonacci(n):\n    pass\n```") is None


# ---------- parser: bare commands (no fence) ----------

def test_extract_bare_ls():
    assert extract_command("ls") == "ls"


def test_extract_bare_cat():
    assert extract_command("cat source_file.py") == "cat source_file.py"


def test_extract_bare_command_list_takes_first_line():
    # what the 1.5B model wrote in run 2: several bare commands in one reply
    reply = "ls\ncat source_file.py\ngit add source_file.py\ngit commit -m 'fix'"
    assert extract_command(reply) == "ls"


def test_extract_bare_write_stops_at_end_marker():
    # what the 1.5B model wrote in run 1: a bare write followed by copied junk
    reply = (
        "cat > source_file.py <<'EOF'\n"
        "def fibonacci(n):\n"
        "    return fibonacci(n-1) + fibonacci(n-2)\n"
        "EOF\n"
        "```\n"
        "\n"
        "(output)\n"
        "(no output)"
    )
    command = extract_command(reply)
    assert command.startswith("cat > source_file.py <<'EOF'")
    assert command.endswith("EOF")
    assert "(output)" not in command
    assert "(output)" not in truncate_after_first_command(reply)


# ---------- stopping generation: is the first command finished yet? ----------

def test_complete_fenced_command():
    assert not command_is_complete("Let me read it.\n```bash\ncat source_file.py\n")
    assert command_is_complete("Let me read it.\n```bash\ncat source_file.py\n```")


def test_complete_fenced_write_only_after_closing_fence():
    partial = "Fixing it.\n```bash\ncat > source_file.py <<'EOF'\ndef f():\n    pass\nEOF\n"
    assert not command_is_complete(partial)
    assert command_is_complete(partial + "```")


def test_complete_bare_cat_needs_end_of_line():
    # don't stop at "cat source" while the model is still writing the file name
    assert not command_is_complete("cat source")
    assert not command_is_complete("cat source_file.py")
    assert command_is_complete("cat source_file.py\n")


def test_complete_bare_ls_needs_end_of_line():
    assert not command_is_complete("ls")
    assert command_is_complete("ls\n")


def test_complete_bare_write_needs_end_marker():
    partial = "cat > source_file.py <<'EOF'\ndef f():\n    pass\n"
    assert not command_is_complete(partial)
    assert command_is_complete(partial + "EOF")


def test_not_complete_without_any_command():
    assert not command_is_complete("Let me think about")
    assert not command_is_complete("Here is the fix:\n```python\ndef f(): pass\n```")


# ---------- truncating replies ----------

MULTI_TURN_REPLY = (
    "Turn 1:\nLet me read it.\n```bash\ncat source_file.py\n```\n"
    "Turn 2:\nFixing it.\n```bash\nls\n```"
)


def test_truncate_keeps_only_first_command():
    assert truncate_after_first_command(MULTI_TURN_REPLY) == (
        "Turn 1:\nLet me read it.\n```bash\ncat source_file.py\n```"
    )


def test_truncate_without_block_is_unchanged():
    assert truncate_after_first_command("I'm done.") == "I'm done."


def test_rollout_stores_truncated_reply():
    # a model that writes several imagined turns in one reply, like the 1.5B did
    def multi_turn_model(messages):
        return MULTI_TURN_REPLY

    rollout = run_rollout(TASK, multi_turn_model)
    first_reply = rollout["messages"][TASK_START]["content"]
    assert "Turn 2" not in first_reply
    assert first_reply.endswith("```")


# ---------- full rollout with the scripted (oracle) model ----------

def test_scripted_rollout_produces_fix():
    rollout = run_rollout(TASK, scripted_model)
    assert "+" + FIXED_LINE in rollout["patch"]


def test_rollout_message_count():
    rollout = run_rollout(TASK, scripted_model)
    # starting conversation, then one assistant reply and one output per turn
    assert len(rollout["messages"]) == TASK_START + 2 * MAX_TURNS


def test_no_command_gets_a_message():
    messages = run_rollout(TASK, scripted_model)["messages"]
    done_index = next(
        i for i, m in enumerate(messages)
        if m["role"] == "assistant" and m["content"] == "I'm done."
    )
    assert messages[done_index + 1]["content"].startswith("No command found")


# ---------- token records (for training) ----------

def test_text_only_model_records_no_turns():
    # the scripted model returns plain strings, so there are no tokens to record
    rollout = run_rollout(TASK, scripted_model)
    assert rollout["turns"] == []


def test_token_model_records_one_turn_per_call():
    # a fake model that reports tokens like QwenModel does. Its "prompt ids" are just
    # 0..n-1 for n messages, so we can check each turn saw the right-sized conversation
    def fake_token_model(messages):
        return {
            "text": "Let me read it.\n```bash\ncat source_file.py\n```",
            "prompt_ids": list(range(len(messages))),
            "completion_ids": [7, 8, 9],
        }

    rollout = run_rollout(TASK, fake_token_model)
    turns = rollout["turns"]
    assert len(turns) == MAX_TURNS
    # turn 0 saw only the starting conversation; each later turn saw 2 more messages
    for i, turn in enumerate(turns):
        assert turn["prompt_ids"] == list(range(TASK_START + 2 * i))
        assert turn["completion_ids"] == [7, 8, 9]