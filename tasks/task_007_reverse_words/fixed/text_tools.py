def reverse_words(sentence):
    """Return the words of sentence in reverse order, separated by single spaces."""
    return " ".join(reversed(sentence.split()))


def word_count(sentence):
    """Return the number of words in sentence."""
    return len(sentence.split())
