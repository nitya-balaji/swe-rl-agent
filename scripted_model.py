from pathlib import Path

from harness import TASK_START

FIXED_FILE = Path(__file__).parent / "tasks" / "task_001_fibonacci" / "fixed" / "source_file.py"


#fake model for testing the harness (ignores the messages and just follows a script)
def scripted_model(messages):
    #skip the few-shot example, its assistant messages aren't turns this model took
    turns_so_far = sum(1 for m in messages[TASK_START:] if m["role"] == "assistant")

    if turns_so_far == 0:
        return "Let me read the code.\n```bash\ncat source_file.py\n```"

    if turns_so_far == 1:
        fixed = FIXED_FILE.read_text()
        #without a trailing newline EOF gets glued to the last line and MockEnv rejects the write
        if not fixed.endswith("\n"):
            fixed += "\n"
        return (
            "The recursion uses n-1 twice. Fixing it.\n"
            "```bash\n"
            "cat > source_file.py <<'EOF'\n"
            f"{fixed}"
            "EOF\n"
            "```"
        )

    return "I'm done."