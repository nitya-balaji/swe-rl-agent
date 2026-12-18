def average(scores):
    """Return the mean of a non-empty list of numbers."""
    return sum(scores) // len(scores)


def highest(scores):
    """Return the highest score."""
    return max(scores)


def letter_grade(score):
    """Return A (90+), B (80+), C (70+) or F."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    return "F"
