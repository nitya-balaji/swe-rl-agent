from ranges import clamp, in_range


def test_clamp_inside_range():
    assert clamp(5, 0, 10) == 5


def test_clamp_above_range():
    assert clamp(15, 0, 10) == 10


def test_clamp_below_range():
    assert clamp(-5, 0, 10) == 0
    assert clamp(0, 0, 10) == 0


def test_in_range():
    assert in_range(5, 0, 10) is True
    assert in_range(11, 0, 10) is False
