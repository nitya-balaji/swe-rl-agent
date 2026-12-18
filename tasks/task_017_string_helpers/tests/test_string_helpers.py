from string_helpers import capitalize_words, initials, truncate


def test_capitalize_words():
    assert capitalize_words("hello world") == "Hello World"


def test_capitalize_mixed_case():
    assert capitalize_words("hELLO wORLD") == "Hello World"


def test_truncate_long_text():
    assert truncate("abcdefghij", 6) == "abc..."


def test_truncate_result_length():
    assert len(truncate("x" * 20, 10)) == 10


def test_truncate_short_text():
    assert truncate("hi", 10) == "hi"


def test_initials():
    assert initials("ada lovelace") == "AL"
