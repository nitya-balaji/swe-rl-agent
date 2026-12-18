import pytest

from math_utils import choose, digit_sum, factorial


def test_factorial_small():
    assert factorial(1) == 1
    assert factorial(5) == 120


def test_factorial_zero():
    assert factorial(0) == 1


def test_choose():
    assert choose(5, 2) == 10


def test_factorial_negative_raises():
    with pytest.raises(ValueError):
        factorial(-1)


def test_digit_sum():
    assert digit_sum(123) == 6
    assert digit_sum(0) == 0
