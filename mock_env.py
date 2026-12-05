from pathlib import Path
import difflib
class MockEnv:
    def __init__(self, task):
        # load the buggy/ files into self.files, and keep a separate copy in self.originals
        self.task = task
        self.files = {}
        buggy_folder = Path(self.task)/"buggy"
        
        for file in buggy_folder.iterdir():
            if not file.is_file():
                continue
            self.files[file.name] = file.read_text()
        self.originals = self.files.copy()
        
    def run(self, command):
        cleaned_command = str(command).strip()
        if cleaned_command.startswith("cat >"):
            split_lines = cleaned_command.splitlines() #cuts each \n in cleaned_command and gives a list (one item per line)
            if "<<" not in str(split_lines[0]):
                return "the write needs a heredoc"
            end_marker = str(split_lines[0]).split("<<")[1].strip("'\" ") # gets the end marker from the first item in split_lines
            if end_marker == "":
                return "missing heredoc marker after <<"
            file_name = str(split_lines[0]).split(">")[1].split("<<")[0].strip() # get the file name that is needed based on what is in the cleaned version of the command (in this case split_lines)
            # creating new files are intentionally blocked to avoid opening a reward hacking route
            if file_name not in self.files:
                existing_files = ", ".join(sorted(self.files))
                return f"cannot create new file {file_name} (existing files: {existing_files})"
            if end_marker != split_lines[-1].strip(): # checking if last line is the end marker before using it in file_content (in case model's reply got cut off halfway)
                return f"end marker '{end_marker}' not found; file left unchanged"
            file_content = "".join(f"{line}\n" for line in split_lines[1:-1])
            self.files[file_name] = file_content #overwrite the file in memory (originals stays untouched for the patch)
            return "" # real bash prints nothing after a successful write
                   
                 
        # "cat " with a space: only match real cat commands (cat <file>) -> not words that merely start with "cat" like "catalog"
        elif cleaned_command.startswith("cat "): 
            file_name = cleaned_command.removeprefix("cat").strip()
            if file_name not in self.files:
                return f"cat: {file_name}: No such file or directory"
            return self.files[file_name]
        
        elif cleaned_command == "ls":
            out = "\n".join(sorted(self.files))
            return out
        
        else:
            return f"{cleaned_command}: Command is not supported"
        
    def patch(self):
        # return a unified diff (like `git diff`) of everything the agent changed (an empty string means no changes)
        diff_parts = []

        # sorted so the patch always lists files in the same order (deterministic)
        for file_name in sorted(self.originals): 
            # keepends=True keeps each line's "\n", which difflib expects
            old_lines = self.originals[file_name].splitlines(keepends=True)
            new_lines = self.files[file_name].splitlines(keepends=True)

           
            diff = difflib.unified_diff(
                #old_lines and new_lines is the actual content to compare
                old_lines,
                new_lines,
                 # a/ and b/ labels are the git format, so the grader can apply it later
                 # fromfile and tofile are "before" and "after" labels (---/+++) 
                 # --- marks the old side (self.originals[file_name])
                 # +++ marks the new side (self.files[file_name])
                 # diff compares the actual content within both files (which is why old_lines and new_lines are used)
                fromfile=f"a/{file_name}", 
                tofile=f"b/{file_name}", 
            )

            # diff results in separate lines (produced one at a time), so this combines those lines into one string (if nothing is changed it adds "") and then appends that string into diff_parts
            diff_parts.append("".join(diff))
            
        # runs after the entire loop and combines every item in the diff_parts list into one string with nothing in btwn
        return "".join(diff_parts)
