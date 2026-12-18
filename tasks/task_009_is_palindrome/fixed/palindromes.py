def normalize(text):
    """Lowercase text and keep only letters and digits."""
    return "".join(ch.lower() for ch in text if ch.isalnum())


def is_palindrome(text):
    """Return True if text reads the same backwards, ignoring case, spaces and punctuation."""
    cleaned = normalize(text)
    return cleaned == cleaned[::-1]
