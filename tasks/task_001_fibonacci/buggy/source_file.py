# F(0) = 0, F(1) = 1, F(n) = F(n-1) + F(n-2) for n >= 2

def fibonacci(n):
    """Return the nth Fibonacci number."""
    if n < 0:
        raise ValueError("n must be non-negative")
    
    if n < 2:
        return n
    return fibonacci(n-1) + fibonacci(n-1)

def binary_search(items, target):
    """Return the index of target in the sorted sequence items, or -1 if absent."""
    lo, hi = 0, len(items) - 1
    
    while lo <= hi:
        mid = (lo + hi) // 2
        if items[mid] == target:
            return mid
        if items[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
