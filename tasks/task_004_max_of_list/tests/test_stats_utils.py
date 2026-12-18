from stats_utils import max_of_list, min_of_list


def test_max_all_negative():
    assert max_of_list([-5, -2, -9]) == -2


def test_max_single_negative():
    assert max_of_list([-3]) == -3


def test_max_positive():
    assert max_of_list([3, 7, 2]) == 7


def test_max_mixed():
    assert max_of_list([-1, 4, 0]) == 4


def test_min():
    assert min_of_list([3, -1, 2]) == -1
