def running_totals(amounts):
    """Return the balance after each amount, e.g. running_totals([5, 10, -3]) == [5, 15, 12]."""
    totals = []
    balance = 0
    for amount in amounts:
        balance += amount
        totals.append(balance)
    return totals


def final_balance(amounts):
    """Return the balance after all amounts."""
    return sum(amounts)
