class MockEnv:
    def __init__(self, task):
        # load the buggy/ files into self.files, and keep a separate copy in self.originals
        self.task = task
    def run(self, command):
        # take a command string and return an output string
        pass
    def patch(self):
        # return the diff between self.originals and self.files
        pass