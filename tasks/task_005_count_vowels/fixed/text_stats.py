VOWELS = "aeiou"


def count_vowels(text):
    """Return how many vowels are in text (case-insensitive)."""
    return sum(1 for ch in text.lower() if ch in VOWELS)


def count_consonants(text):
    """Return how many letters in text are not vowels (case-insensitive)."""
    return sum(1 for ch in text.lower() if ch.isalpha() and ch not in VOWELS)
