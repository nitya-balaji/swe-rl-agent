import difflib
from pathlib import Path

#shown to the model whenever it sends a command we can't run
AVAILABLE_COMMANDS = "Available commands: ls, cat <file>, cat > <file> <<'EOF' ... EOF"


class MockEnv:
    def __init__(self, task):
        self.task = task
        self.files = {}
        buggy_folder = Path(self.task) / "buggy"
        for file in buggy_folder.iterdir():
            if not file.is_file():
                continue
            self.files[file.name] = file.read_text()
        self.originals = self.files.copy() #untouched copy, needed for the patch at the end

    def run(self, command):
        cleaned_command = str(command).strip()

        if cleaned_command == "":
            return f"Empty command. {AVAILABLE_COMMANDS}"

        #has to come before the cat > check bc "cat >>" also starts with "cat >"
        if cleaned_command.startswith("cat >>"):
            return "Appending with >> is not supported; use cat > to rewrite the whole file."

        #write -> cat > file <<'EOF' ... EOF
        if cleaned_command.startswith("cat >"):
            split_lines = cleaned_command.splitlines() #[0] = the cat > line, middle = new content, last = end marker

            if "<<" not in split_lines[0]:
                return "the write needs a heredoc"

            end_marker = split_lines[0].split("<<")[1].strip("'\" ")
            if end_marker == "":
                return "missing heredoc marker after <<"

            file_name = split_lines[0].split(">")[1].split("<<")[0].strip()

            #no new files allowed (also stops reward hacking e.g. adding a conftest.py)
            if file_name not in self.files:
                existing_files = ", ".join(sorted(self.files))
                return f"cannot create new file {file_name} (existing files: {existing_files})"

            #if the marker is missing the reply probably got cut off, so don't write half a file
            if end_marker != split_lines[-1].strip():
                return f"end marker '{end_marker}' not found; file left unchanged"

            file_content = "".join(f"{line}\n" for line in split_lines[1:-1])

            self.files[file_name] = file_content

            return "" #real bash prints nothing after a write

        elif cleaned_command.startswith("cat "): #space after cat so words like "catalog" don't count
            file_name = cleaned_command.removeprefix("cat").strip()
            if file_name not in self.files:
                existing_files = ", ".join(sorted(self.files))
                return f"cat: {file_name}: No such file or directory (existing files: {existing_files})"
            return self.files[file_name]

        elif cleaned_command == "ls":
            return "\n".join(sorted(self.files))

        else:
            #only echo the first line back so a long script doesn't bury the error
            first_line = cleaned_command.splitlines()[0]
            return f"Command not supported: {first_line}. {AVAILABLE_COMMANDS}"

    def patch(self):
        diff_parts = []

        for file_name in sorted(self.originals):
            #keepends=True bc difflib needs the \n on each line
            old_lines = self.originals[file_name].splitlines(keepends=True)
            new_lines = self.files[file_name].splitlines(keepends=True)

            diff = difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{file_name}",
                tofile=f"b/{file_name}",
            )

            diff_parts.append("".join(diff)) #unchanged file just adds ""

        return "".join(diff_parts)