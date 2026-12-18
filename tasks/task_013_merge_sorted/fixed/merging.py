def merge_sorted(a, b):
    """Merge two sorted lists into one sorted list containing every item of both."""
    result = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1
    result.extend(a[i:])
    result.extend(b[j:])
    return result


def is_sorted(items):
    """Return True if items is in non-decreasing order."""
    return all(items[k] <= items[k + 1] for k in range(len(items) - 1))
