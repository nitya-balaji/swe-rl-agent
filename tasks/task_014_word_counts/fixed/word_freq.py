def word_counts(text):
    """Return a dict mapping each lowercase word in text to how many times it appears."""
    counts = {}
    for word in text.lower().split():
        if word in counts:
            counts[word] += 1
        else:
            counts[word] = 1
    return counts


def most_common(text):
    """Return the word that appears most often, or None for empty text."""
    counts = word_counts(text)
    if not counts:
        return None
    return max(counts, key=counts.get)
