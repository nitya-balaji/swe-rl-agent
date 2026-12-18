from number_theory import divisors, gcd, lcm


def test_gcd():
    assert gcd(12, 18) == 6
    assert gcd(17, 5) == 1


def test_gcd_with_zero():
    assert gcd(7, 0) == 7


def test_lcm():
    assert lcm(4, 6) == 12


def test_divisors():
    assert divisors(12) == [1, 2, 3, 4, 6, 12]


def test_divisors_of_prime():
    assert divisors(7) == [1, 7]
