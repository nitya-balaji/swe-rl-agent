# A prime is a whole number greater than 1 whose only divisors are 1 and itself.

def is_prime(n):
    """Return True if n is a prime number."""
    if n < 2:
        return False
    for d in range(2, int(n ** 0.5) + 1):
        if n % d == 0:
            return False
    return True


def primes_up_to(limit):
    """Return all primes from 2 up to and including limit."""
    return [n for n in range(2, limit + 1) if is_prime(n)]
