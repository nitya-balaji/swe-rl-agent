def parser(response):
    # search from the beginning of the response and return the position where the opening fence starts
    start = response.find("```bash") 
    if start == -1:
        return None
    cmd_start = start + len("```bash") # find the position where the command itself begins
    end = response.find("```", cmd_start) # position of closing fence
    if end == -1:
        return None
    out = response[cmd_start:end].strip() # take the command itself and strip newlines on either side
    return out
        
def system_prompt():
    pass

def main():
    # main loop btwn system prompt and issue prompt
    pass