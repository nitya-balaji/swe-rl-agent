def clamp(x, lo, hi):
    """Return x limited to the range [lo, hi]."""
    return max(lo, min(x, hi))


def in_range(x, lo, hi):
    """Return True if lo <= x <= hi."""
    return lo <= x <= hi
