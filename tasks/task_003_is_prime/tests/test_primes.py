from primes import is_prime, primes_up_to


def test_zero_and_one_are_not_prime():
    assert is_prime(0) is False
    assert is_prime(1) is False


def test_negative_numbers_are_not_prime():
    assert is_prime(-7) is False


def test_small_primes():
    for n in (2, 3, 5, 7, 13):
        assert is_prime(n) is True


def test_composites():
    for n in (4, 9, 15, 21):
        assert is_prime(n) is False


def test_primes_up_to():
    assert primes_up_to(20) == [2, 3, 5, 7, 11, 13, 17, 19]
