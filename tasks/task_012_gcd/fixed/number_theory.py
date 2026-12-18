# Euclid's algorithm: gcd(a, b) = gcd(b, a % b), and gcd(a, 0) = a.


def gcd(a, b):
    """Return the greatest common divisor of two non-negative integers."""
    while b != 0:
        a, b = b, a % b
    return a


def lcm(a, b):
    """Return the least common multiple of two positive integers."""
    return a * b // gcd(a, b)


def divisors(n):
    """Return all positive divisors of n in increasing order."""
    return [d for d in range(1, n + 1) if n % d == 0]
