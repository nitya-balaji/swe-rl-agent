from pathlib import Path

from harness import TASK_START

FIXED_FILE = Path(__file__).parent / "tasks" / "task_001_fibonacci" / "fixed" / "source_file.py"


def scripted_model(messages):
    """A fake model for testing the harness. It ignores what the messages say
    and replies with a fixed script, based on how many turns it has taken."""
    # count only the agent's own replies: the few-shot example before TASK_START
    # also contains assistant messages, and those aren't turns this model took
    turns_so_far = sum(1 for m in messages[TASK_START:] if m["role"] == "assistant")

    if turns_so_far == 0:
        return "Let me read the code.\n```bash\ncat source_file.py\n```"

    if turns_so_far == 1:
        fixed = FIXED_FILE.read_text()
        # the file may not end with a newline; without one, EOF would be glued
        # onto the last line of code and MockEnv would reject the write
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