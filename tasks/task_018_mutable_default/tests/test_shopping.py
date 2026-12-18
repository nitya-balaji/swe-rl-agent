from shopping import add_item, total_price


def test_new_list_each_call():
    add_item("apple")
    assert add_item("pear") == ["pear"]


def test_earlier_result_not_changed():
    first = add_item("a")
    add_item("b")
    assert first == ["a"]


def test_add_to_given_list():
    items = ["milk"]
    assert add_item("eggs", items) == ["milk", "eggs"]
    assert items == ["milk", "eggs"]


def test_total_price():
    assert total_price([1.10, 2.20]) == 3.3
