def flatten(items):
    """Return a flat list of all non-list values in items, however deeply nested."""
    result = []
    for item in items:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result


def depth(items):
    """Return how deeply nested a list is: [] and [1] have depth 1, [[1]] has depth 2."""
    if not isinstance(items, list):
        return 0
    return 1 + max((depth(x) for x in items), default=0)
