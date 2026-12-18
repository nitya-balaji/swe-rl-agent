from nested import depth, flatten


def test_flatten_two_levels():
    assert flatten([1, [2, [3, 4]]]) == [1, 2, 3, 4]


def test_flatten_deep():
    assert flatten([[[[1]]], 2]) == [1, 2]


def test_flatten_already_flat():
    assert flatten([1, 2, 3]) == [1, 2, 3]


def test_flatten_one_level():
    assert flatten([1, [2, 3], 4]) == [1, 2, 3, 4]


def test_flatten_empty():
    assert flatten([]) == []
    assert flatten([[]]) == []


def test_depth():
    assert depth([1, 2]) == 1
    assert depth([1, [2, [3]]]) == 3
