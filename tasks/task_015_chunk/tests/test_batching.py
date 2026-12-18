from batching import chunk, unchunk


def test_chunk_with_remainder():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]


def test_chunk_size_larger_than_list():
    assert chunk([1, 2], 5) == [[1, 2]]


def test_chunk_exact():
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]


def test_chunk_empty():
    assert chunk([], 3) == []


def test_unchunk():
    assert unchunk([[1, 2], [3]]) == [1, 2, 3]
