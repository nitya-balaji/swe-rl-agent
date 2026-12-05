# Ensuring that the correct files are read into self.files
from mock_env import MockEnv
from pathlib import Path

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

# ------- tests ------------

# test correct buggy file has been loaded
def test_loads_buggy_files():
    env = MockEnv(TASK)
    # the loop found the file and used its name as the key
    assert "source_file.py" in env.files
    # the contents are the real code, and the buggy version
    assert BUGGY_LINE in env.files["source_file.py"]

# test read-only commands (ls, cat, etc.)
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

def test_unsupported_command():
    env = MockEnv(TASK)
    assert "not supported" in env.run("rm source_file.py")

# test patch without any edits made (empty string should be returned)
def test_patch_empty_without_edits():
    env = MockEnv(TASK)
    assert env.patch() == ""

# test writing commands (cat >)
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
    
# test patch after an edit is made 
def test_patch_shows_the_fix():
    env = MockEnv(TASK)
    env.run(oracle_write_command())
    patch = env.patch()
    assert "-" + BUGGY_LINE in patch
    assert "+" + FIXED_LINE in patch

