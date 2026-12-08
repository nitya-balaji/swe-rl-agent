from pathlib import Path

FIXED_FILE = Path(__file__).parent / "tasks" / "task_001_fibonacci" / "fixed" / "source_file.py"


def scripted_model(messages):
    """A fake model for testing the harness. It ignores what the messages say
    and replies with a fixed script, based on how many turns it has taken"""
    turns_so_far = sum(1 for m in messages if m["role"] == "assistant")

    if turns_so_far == 0:
        return "Let me read the code.\n```bash\ncat source_file.py\n```"

    if turns_so_far == 1:
        fixed = FIXED_FILE.read_text()
        return (
            "The recursion uses n-1 twice. Fixing it.\n"
            "```bash\n"
            "cat > source_file.py <<'EOF'\n"
            f"{fixed}"
            "EOF\n"
            "```"
        )

    return "I'm done."