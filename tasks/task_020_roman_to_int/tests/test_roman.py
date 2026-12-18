from roman import is_valid_roman, roman_to_int


def test_subtractive_numerals():
    assert roman_to_int("IV") == 4
    assert roman_to_int("IX") == 9


def test_additive_numerals():
    assert roman_to_int("VI") == 6
    assert roman_to_int("XV") == 15


def test_long_numeral():
    assert roman_to_int("MCMXCIV") == 1994


def test_repeated_letters():
    assert roman_to_int("III") == 3
    assert roman_to_int("XX") == 20


def test_is_valid_roman():
    assert is_valid_roman("XIV") is True
    assert is_valid_roman("XIZ") is False
    assert is_valid_roman("") is False
