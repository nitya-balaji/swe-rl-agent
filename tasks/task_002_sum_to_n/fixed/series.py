def sum_to_n(n):
    """Return 1 + 2 + ... + n (0 when n is 0 or negative)."""
    total = 0
    for i in range(1, n + 1):
        total += i
    return total


def sum_of_squares(n):
    """Return 1*1 + 2*2 + ... + n*n (0 when n is 0 or negative)."""
    total = 0
    for i in range(1, n + 1):
        total += i * i
    return total
