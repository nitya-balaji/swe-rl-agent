from accounts import final_balance, running_totals


def test_running_totals_example():
    assert running_totals([5, 10, -3]) == [5, 15, 12]


def test_single_amount():
    assert running_totals([7]) == [7]


def test_empty():
    assert running_totals([]) == []


def test_final_balance():
    assert final_balance([5, 10, -3]) == 12
