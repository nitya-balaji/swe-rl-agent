# factorial(0) = 1, and factorial(n) = n * factorial(n - 1) for n > 0


def factorial(n):
    """Return n! for a non-negative integer n."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return 1
    return n * factorial(n - 1)


def choose(n, k):
    """Return the number of ways to choose k items from n."""
    return factorial(n) // (factorial(k) * factorial(n - k))


def digit_sum(n):
    """Return the sum of the digits of n."""
    return sum(int(d) for d in str(abs(n)))
