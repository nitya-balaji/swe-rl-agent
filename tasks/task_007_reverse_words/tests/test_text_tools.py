from text_tools import reverse_words, word_count


def test_reverse_two_words():
    assert reverse_words("hello world") == "world hello"


def test_reverse_sentence():
    assert reverse_words("the quick brown fox") == "fox brown quick the"


def test_reverse_single_word():
    assert reverse_words("hello") == "hello"


def test_reverse_empty():
    assert reverse_words("") == ""


def test_word_count():
    assert word_count("a b c") == 3
    assert word_count("") == 0
