from merging import is_sorted, merge_sorted


def test_merge_second_list_longer():
    assert merge_sorted([1, 3], [2, 4, 6, 8]) == [1, 2, 3, 4, 6, 8]


def test_merge_empty_first_list():
    assert merge_sorted([], [1, 2]) == [1, 2]


def test_merge_first_list_longer():
    assert merge_sorted([1, 4, 9], [2]) == [1, 2, 4, 9]


def test_merge_both_empty():
    assert merge_sorted([], []) == []


def test_is_sorted():
    assert is_sorted([1, 2, 2, 5]) is True
    assert is_sorted([3, 1]) is False
