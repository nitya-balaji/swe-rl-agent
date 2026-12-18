from palindromes import is_palindrome, normalize


def test_mixed_case():
    assert is_palindrome("Racecar") is True


def test_spaces_and_punctuation():
    assert is_palindrome("A man, a plan, a canal: Panama") is True


def test_simple_palindrome():
    assert is_palindrome("racecar") is True
    assert is_palindrome("") is True


def test_not_palindrome():
    assert is_palindrome("hello") is False
    assert is_palindrome("Hello") is False


def test_normalize():
    assert normalize("Hi, There!") == "hithere"
