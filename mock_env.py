from pathlib import Path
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
            return "not implemented yet"
        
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
        # return the diff between self.originals and self.files
        pass
