from series import sum_of_squares, sum_to_n


def test_sum_to_n_small():
    assert sum_to_n(1) == 1
    assert sum_to_n(3) == 6


def test_sum_to_n_larger():
    assert sum_to_n(10) == 55
    assert sum_to_n(100) == 5050


def test_sum_to_n_zero_and_negative():
    assert sum_to_n(0) == 0
    assert sum_to_n(-5) == 0


def test_sum_of_squares():
    assert sum_of_squares(3) == 14
    assert sum_of_squares(0) == 0
