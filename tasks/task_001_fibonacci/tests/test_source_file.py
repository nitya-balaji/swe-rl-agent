# imports whichever source_file.py sits next to this file (the grader puts the
# agent's version here) — don't change this to a full path
from source_file import binary_search, fibonacci
import pytest

def test_fibonacci_negative_input():
    with pytest.raises(ValueError):
        fibonacci(-1)
        
def test_fibonacci_base_case():
    assert fibonacci(0) == 0
    assert fibonacci(1) == 1

def test_fibonacci_small_input():
    assert fibonacci(2) == 1
    assert fibonacci(3) == 2
    assert fibonacci(4) == 3

def test_fibonacci_large_input():
    assert fibonacci(5) == 5
    assert fibonacci(6) == 8
    assert fibonacci(7) == 13
    assert fibonacci(8) == 21
    assert fibonacci(9) == 34

def test_binary_search():
    items = [1,3,5,7,9,11]
    assert binary_search(items, 1) == 0
    assert binary_search(items, 3) == 1
    assert binary_search(items, 5) == 2
    assert binary_search(items, 7) == 3
    assert binary_search(items, 9) == 4
    assert binary_search(items, 11) == 5

def test_binary_search_missing_target():
    items = [1,2,3,4,5]
    assert binary_search(items, 0) == -1
    assert binary_search(items, 7) == -1
    
def test_binary_search_empty_list():
    items = []
    assert binary_search(items, 1) == -1
