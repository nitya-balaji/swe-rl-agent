def capitalize_words(text):
    """Return text with the first letter of each word uppercase and the rest lowercase."""
    return " ".join(word.capitalize() for word in text.split(" "))


def truncate(text, limit):
    """Return text unchanged if it has at most limit characters. Otherwise cut it
    so that, with "..." added at the end, the result is exactly limit characters."""
    if len(text) <= limit:
        return text
    return text[:limit - 3] + "..."


def initials(name):
    """Return the uppercase first letter of each word in name."""
    return "".join(word[0].upper() for word in name.split())
