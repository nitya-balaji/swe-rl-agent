def max_of_list(items):
    """Return the largest value in a non-empty list of numbers."""
    largest = items[0]
    for x in items:
        if x > largest:
            largest = x
    return largest


def min_of_list(items):
    """Return the smallest value in a non-empty list of numbers."""
    smallest = items[0]
    for x in items[1:]:
        if x < smallest:
            smallest = x
    return smallest
