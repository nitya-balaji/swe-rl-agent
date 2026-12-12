import difflib
from pathlib import Path

# shown to the model whenever it sends something we can't run, so it knows how to recover
AVAILABLE_COMMANDS = "Available commands: ls, cat <file>, cat > <file> <<'EOF' ... EOF"


class MockEnv:
    def __init__(self, task):
        # load the buggy/ files into self.files, and keep a separate copy in self.originals
        self.task = task
        self.files = {}
        buggy_folder = Path(self.task) / "buggy"
        for file in buggy_folder.iterdir():
            if not file.is_file():
                continue
            self.files[file.name] = file.read_text()
        self.originals = self.files.copy()

    def run(self, command):
        # take a command string and return an output string (never crash, never return None)
        cleaned_command = str(command).strip()

        # an empty bash block: nothing to run (and nothing to show in the error)
        if cleaned_command == "":
            return f"Empty command. {AVAILABLE_COMMANDS}"

        # appending (>>) isn't supported: the model must rewrite the whole file.
        # checked before "cat >" because "cat >>" also starts with "cat >"
        if cleaned_command.startswith("cat >>"):
            return "Appending with >> is not supported; use cat > to rewrite the whole file."

        # write: cat > <file> <<'MARKER' ... MARKER
        # (checked before plain "cat " because every write also starts with "cat ")
        if cleaned_command.startswith("cat >"):
            # one item per line: [0] = instructions, middle = new content, last = end marker
            split_lines = cleaned_command.splitlines()

            # a write must use a heredoc (<<) to supply the new content
            if "<<" not in split_lines[0]:
                return "the write needs a heredoc"

            # end marker = text after <<, without quotes or spaces (e.g. EOF)
            end_marker = split_lines[0].split("<<")[1].strip("'\" ")
            if end_marker == "":
                return "missing heredoc marker after <<"

            # file name = text between > and <<
            file_name = split_lines[0].split(">")[1].split("<<")[0].strip()

            # creating new files is intentionally blocked: tasks only need edits to
            # existing files, the error helps the model fix typos, and it closes a
            # reward-hacking route (e.g. a conftest.py that changes how tests run)
            if file_name not in self.files:
                existing_files = ", ".join(sorted(self.files))
                return f"cannot create new file {file_name} (existing files: {existing_files})"

            # the last line must be the end marker; otherwise the reply may have been
            # cut off, so reject it rather than write a half-finished file
            if end_marker != split_lines[-1].strip():
                return f"end marker '{end_marker}' not found; file left unchanged"

            # new content = lines between the first line and the marker, each ending
            # in a newline (so the file ends with one, like a real file)
            file_content = "".join(f"{line}\n" for line in split_lines[1:-1])

            # overwrite the file in memory (originals stay untouched for the patch)
            self.files[file_name] = file_content

            # real bash prints nothing after a successful write
            return ""

        # "cat " with a space: only match real cat commands (cat <file>),
        # not words that merely start with "cat" like "catalog"
        elif cleaned_command.startswith("cat "):
            file_name = cleaned_command.removeprefix("cat").strip()
            if file_name not in self.files:
                # bash's wording, plus the real file names so the model can correct itself
                existing_files = ", ".join(sorted(self.files))
                return f"cat: {file_name}: No such file or directory (existing files: {existing_files})"
            return self.files[file_name]

        elif cleaned_command == "ls":
            # sorted so the listing is always in the same order
            return "\n".join(sorted(self.files))

        else:
            # error first, then only the command's first line, so a long script
            # isn't echoed back to the model and the error isn't buried at the end
            first_line = cleaned_command.splitlines()[0]
            return f"Command not supported: {first_line}. {AVAILABLE_COMMANDS}"

    def patch(self):
        # return a unified diff (like `git diff`) of everything the agent changed;
        # an empty string means no changes
        diff_parts = []

        # sorted so the patch always lists files in the same order (deterministic)
        for file_name in sorted(self.originals):
            # keepends=True keeps each line's "\n", which difflib expects
            old_lines = self.originals[file_name].splitlines(keepends=True)
            new_lines = self.files[file_name].splitlines(keepends=True)

            diff = difflib.unified_diff(
                old_lines,                   # the actual content to compare: before
                new_lines,                   # and after
                fromfile=f"a/{file_name}",   # --- label: the old side (self.originals)
                tofile=f"b/{file_name}",     # +++ label: the new side (self.files)
            )

            # unified_diff yields lines one at a time; join them into one string.
            # an unchanged file yields nothing, so it adds "" here automatically
            diff_parts.append("".join(diff))

        return "".join(diff_parts)