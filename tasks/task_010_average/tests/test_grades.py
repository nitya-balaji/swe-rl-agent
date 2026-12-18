from grades import average, highest, letter_grade


def test_average_with_fraction():
    assert average([1, 2]) == 1.5


def test_average_of_grades():
    assert average([90, 85, 80, 78]) == 83.25


def test_average_whole_number():
    assert average([2, 4, 6]) == 4


def test_highest():
    assert highest([70, 95, 88]) == 95


def test_letter_grade():
    assert letter_grade(93) == "A"
    assert letter_grade(85) == "B"
    assert letter_grade(71) == "C"
    assert letter_grade(50) == "F"
