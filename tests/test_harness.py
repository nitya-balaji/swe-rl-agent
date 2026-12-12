from pathlib import Path

from harness import MAX_TURNS, extract_command, run_rollout
from scripted_model import scripted_model

REPO_ROOT = Path(__file__).parent.parent
TASK = REPO_ROOT / "tasks" / "task_001_fibonacci"

FIXED_LINE = "    return fibonacci(n-1) + fibonacci(n-2)"


# ---------- parser: bash blocks ----------

def test_extract_simple_command():
    reply = "Let me read the code.\n```bash\ncat source_file.py\n```"
    assert extract_command(reply) == "cat source_file.py"


def test_extract_multiline_heredoc():
    # the scripted model's second reply (it has taken one turn already)
    reply = scripted_model([{"role": "assistant", "content": ""}])
    command = extract_command(reply)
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
    # what the model wrote in the Colab run: a fence with no language tag
    assert extract_command("```\nls\n```") == "ls"


def test_extract_sh_fence():
    assert extract_command("Reading it.\n```sh\ncat source_file.py\n```") == "cat source_file.py"


def test_extract_tag_is_case_insensitive():
    assert extract_command("```Bash\nls\n```") == "ls"


def test_extract_skips_python_block():
    reply = "Here is the fix:\n```python\ndef f(): pass\n```\nNow:\n```bash\nls\n```"
    assert extract_command(reply) == "ls"


def test_extract_only_python_block_returns_none():
    # what the model wrote in turn 1 of the Colab run: code, not a command
    assert extract_command("Fixed version:\n```python\ndef fibonacci(n):\n    pass\n```") is None


# ---------- full rollout with the scripted (oracle) model ----------

def test_scripted_rollout_produces_fix():
    rollout = run_rollout(TASK, scripted_model)
    assert "+" + FIXED_LINE in rollout["patch"]


def test_rollout_message_count():
    rollout = run_rollout(TASK, scripted_model)
    # system + issue, then one assistant reply and one output per turn
    assert len(rollout["messages"]) == 2 + 2 * MAX_TURNS


def test_no_command_gets_a_message():
    messages = run_rollout(TASK, scripted_model)["messages"]
    done_index = next(
        i for i, m in enumerate(messages)
        if m["role"] == "assistant" and m["content"] == "I'm done."
    )
    assert messages[done_index + 1]["content"].startswith("No command found")