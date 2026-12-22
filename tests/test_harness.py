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


def test_initial_messages_structure():
    messages = initial_messages(TASK, "source_file.py")
    assert len(messages) == TASK_START
    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"].startswith("Now the real task.")
    assert "source_file.py" in messages[-1]["content"]


#the few-shot replies have to use the same format we ask the model for
def test_example_assistant_messages_use_fenced_commands():
    messages = initial_messages(TASK, "source_file.py")
    example_replies = [m for m in messages[:TASK_START] if m["role"] == "assistant"]
    assert len(example_replies) == 2
    for reply in example_replies:
        assert "```bash" in reply["content"]
        assert extract_command(reply["content"]) is not None


def test_extract_simple_command():
    reply = "Let me read the code.\n```bash\ncat source_file.py\n```"
    assert extract_command(reply) == "cat source_file.py"


def test_extract_multiline_heredoc():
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


#model got cut off before closing the block
def test_extract_unclosed_block_returns_none():
    reply = "Fixing it.\n```bash\ncat > source_file.py <<'EOF'\ndef fib"
    assert extract_command(reply) is None


def test_extract_plain_fence_without_tag():
    assert extract_command("```\nls\n```") == "ls"


def test_extract_sh_fence():
    assert extract_command("Reading it.\n```sh\ncat source_file.py\n```") == "cat source_file.py"


def test_extract_tag_is_case_insensitive():
    assert extract_command("```Bash\nls\n```") == "ls"


def test_extract_skips_python_block():
    reply = "Here is the fix:\n```python\ndef f(): pass\n```\nNow:\n```bash\nls\n```"
    assert extract_command(reply) == "ls"


def test_extract_only_python_block_returns_none():
    assert extract_command("Fixed version:\n```python\ndef fibonacci(n):\n    pass\n```") is None


def test_extract_bare_ls():
    assert extract_command("ls") == "ls"


def test_extract_bare_cat():
    assert extract_command("cat source_file.py") == "cat source_file.py"


#models sometimes dump a whole list of commands, only the first one counts
def test_extract_bare_command_list_takes_first_line():
    reply = "ls\ncat source_file.py\ngit add source_file.py\ngit commit -m 'fix'"
    assert extract_command(reply) == "ls"


#bare write followed by stuff the model made up (fake output etc)
def test_extract_bare_write_stops_at_end_marker():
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


#command_is_complete is what tells generate() to stop
def test_complete_fenced_command():
    assert not command_is_complete("Let me read it.\n```bash\ncat source_file.py\n")
    assert command_is_complete("Let me read it.\n```bash\ncat source_file.py\n```")


def test_complete_fenced_write_only_after_closing_fence():
    partial = "Fixing it.\n```bash\ncat > source_file.py <<'EOF'\ndef f():\n    pass\nEOF\n"
    assert not command_is_complete(partial)
    assert command_is_complete(partial + "```")


def test_complete_bare_cat_needs_end_of_line():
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
    def multi_turn_model(messages):
        return MULTI_TURN_REPLY

    rollout = run_rollout(TASK, multi_turn_model)
    first_reply = rollout["messages"][TASK_START]["content"]
    assert "Turn 2" not in first_reply
    assert first_reply.endswith("```")


def test_scripted_rollout_produces_fix():
    rollout = run_rollout(TASK, scripted_model)
    assert "+" + FIXED_LINE in rollout["patch"]


def test_rollout_message_count():
    rollout = run_rollout(TASK, scripted_model)
    assert len(rollout["messages"]) == TASK_START + 2 * MAX_TURNS


#scripted model says "I'm done." on its last turn, which has no command
def test_no_command_gets_a_message():
    messages = run_rollout(TASK, scripted_model)["messages"]
    done_index = next(
        i for i, m in enumerate(messages)
        if m["role"] == "assistant" and m["content"] == "I'm done."
    )
    assert messages[done_index + 1]["content"].startswith("No command found")


def test_text_only_model_records_no_turns():
    rollout = run_rollout(TASK, scripted_model)
    assert rollout["turns"] == [] #scripted model only returns text so there are no token ids


def test_token_model_records_one_turn_per_call():
    def fake_token_model(messages):
        return {
            "text": "Let me read it.\n```bash\ncat source_file.py\n```",
            "prompt_ids": list(range(len(messages))),
            "completion_ids": [7, 8, 9],
        }

    rollout = run_rollout(TASK, fake_token_model)
    turns = rollout["turns"]
    assert len(turns) == MAX_TURNS
    for i, turn in enumerate(turns):
        assert turn["prompt_ids"] == list(range(TASK_START + 2 * i))
        assert turn["completion_ids"] == [7, 8, 9]