def add_item(item, items=None):
    """Add item to items and return the list. If no list is given, start a new empty one."""
    if items is None:
        items = []
    items.append(item)
    return items


def total_price(prices):
    """Return the sum of prices, rounded to 2 decimal places."""
    return round(sum(prices), 2)
