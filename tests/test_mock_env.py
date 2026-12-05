# Ensuring that the correct files are read into self.files
from mock_env import MockEnv
def test_loads_buggy_files():
    env = MockEnv("tasks/task_001_fibonacci")
    # the loop found the file and used its name as the key
    assert "source_file.py" in env.files
    # the contents are the real code, and the buggy version
    assert "fibonacci(n-1) + fibonacci(n-1)" in env.files["source_file.py"]