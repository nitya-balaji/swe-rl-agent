from pathlib import Path

from mock_env import MockEnv

# build paths from this test file's location, so the tests work
# no matter which folder pytest is run from
REPO_ROOT = Path(__file__).parent.parent
TASK = REPO_ROOT / "tasks" / "task_001_fibonacci"

BUGGY_LINE = "    return fibonacci(n-1) + fibonacci(n-1)"
FIXED_LINE = "    return fibonacci(n-1) + fibonacci(n-2)"


def fixed_contents():
    """The reference fix (oracle), guaranteed to end with a newline."""
    text = (TASK / "fixed" / "source_file.py").read_text()
    if not text.endswith("\n"):
        text += "\n"
    return text


def oracle_write_command():
    """A cat > heredoc command that overwrites source_file.py with the fix."""
    return "cat > source_file.py <<'EOF'\n" + fixed_contents() + "EOF"


# ---------- loading ----------

def test_loads_buggy_files():
    env = MockEnv(TASK)
    assert "source_file.py" in env.files
    assert BUGGY_LINE in env.files["source_file.py"]


# ---------- read-only commands ----------

def test_ls_lists_files():
    env = MockEnv(TASK)
    assert "source_file.py" in env.run("ls")


def test_cat_returns_file_contents():
    env = MockEnv(TASK)
    assert env.run("cat source_file.py") == env.files["source_file.py"]


def test_cat_missing_file_returns_error():
    env = MockEnv(TASK)
    result = env.run("cat missing.py")
    assert isinstance(result, str)
    assert "No such file" in result


def test_cat_missing_file_lists_existing_files():
    env = MockEnv(TASK)
    result = env.run("cat greet.py")
    assert "No such file" in result
    assert "source_file.py" in result


# ---------- unsupported and empty commands ----------

def test_unsupported_command():
    env = MockEnv(TASK)
    assert "not supported" in env.run("rm source_file.py")


def test_unsupported_multiline_command_shows_only_first_line():
    env = MockEnv(TASK)
    result = env.run("#!/bin/bash\necho hello\necho world")
    assert result.startswith("Command not supported")
    assert "#!/bin/bash" in result      # the first line is shown
    assert "echo world" not in result   # the rest of the script is not echoed back


def test_unsupported_command_lists_available_commands():
    env = MockEnv(TASK)
    assert "Available commands" in env.run("rm source_file.py")


def test_empty_command_returns_message():
    env = MockEnv(TASK)
    assert "Empty command" in env.run("")


# ---------- patch with no edits ----------

def test_patch_empty_without_edits():
    env = MockEnv(TASK)
    assert env.patch() == ""


# ---------- write command ----------

def test_oracle_write_replaces_file():
    env = MockEnv(TASK)
    assert env.run(oracle_write_command()) == ""
    assert env.files["source_file.py"] == fixed_contents()


def test_cat_sees_edit_after_write():
    env = MockEnv(TASK)
    env.run(oracle_write_command())
    assert env.run("cat source_file.py") == fixed_contents()


def test_originals_untouched_after_write():
    env = MockEnv(TASK)
    env.run(oracle_write_command())
    assert BUGGY_LINE in env.originals["source_file.py"]


def test_write_without_end_marker_is_rejected():
    env = MockEnv(TASK)
    command = "cat > source_file.py <<'EOF'\n" + fixed_contents()  # no EOF line
    result = env.run(command)
    assert "not found" in result
    assert BUGGY_LINE in env.files["source_file.py"]  # file unchanged


def test_write_to_new_file_is_blocked():
    env = MockEnv(TASK)
    result = env.run("cat > conftest.py <<'EOF'\nprint('hi')\nEOF")
    assert "cannot create new file" in result
    assert "conftest.py" not in env.files


def test_append_is_rejected():
    env = MockEnv(TASK)
    result = env.run("cat >> source_file.py <<'EOF'\nx = 1\nEOF")
    assert "not supported" in result
    assert env.patch() == ""  # file unchanged


# ---------- patch after an edit ----------

def test_patch_shows_the_fix():
    env = MockEnv(TASK)
    env.run(oracle_write_command())
    patch = env.patch()
    assert "-" + BUGGY_LINE in patch
    assert "+" + FIXED_LINE in patch