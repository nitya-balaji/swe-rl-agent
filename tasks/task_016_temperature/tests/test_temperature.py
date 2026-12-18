from pytest import approx

from temperature import celsius_to_fahrenheit, fahrenheit_to_celsius, is_freezing


def test_c_to_f_freezing_point():
    assert celsius_to_fahrenheit(0) == approx(32)


def test_c_to_f_boiling_point():
    assert celsius_to_fahrenheit(100) == approx(212)


def test_f_to_c_boiling_point():
    assert fahrenheit_to_celsius(212) == approx(100)


def test_f_to_c_body_temperature():
    assert fahrenheit_to_celsius(98.6) == approx(37)


def test_f_to_c_freezing_point():
    assert fahrenheit_to_celsius(32) == approx(0)


def test_is_freezing():
    assert is_freezing(-5) is True
    assert is_freezing(0) is True
    assert is_freezing(3) is False
