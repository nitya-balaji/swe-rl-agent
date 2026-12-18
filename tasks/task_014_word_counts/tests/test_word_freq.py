from word_freq import most_common, word_counts


def test_repeated_word():
    assert word_counts("the cat the dog the")["the"] == 3


def test_case_insensitive():
    assert word_counts("Hi hi HI") == {"hi": 3}


def test_most_common():
    assert most_common("b a a") == "a"


def test_unique_words():
    assert word_counts("one two three") == {"one": 1, "two": 1, "three": 1}


def test_empty_text():
    assert word_counts("") == {}
    assert most_common("") is None
