from text_stats import count_consonants, count_vowels


def test_count_vowels_with_u():
    assert count_vowels("umbrella") == 3


def test_count_consonants_with_u():
    assert count_consonants("tub") == 2


def test_count_vowels_basic():
    assert count_vowels("hello") == 2


def test_count_vowels_uppercase():
    assert count_vowels("AEIO") == 4


def test_count_consonants_basic():
    assert count_consonants("hello") == 3


def test_empty_text():
    assert count_vowels("") == 0
    assert count_consonants("") == 0
