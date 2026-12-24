import pytest

from ledger import Ledger, check


@pytest.mark.parametrize(
    "fault,action,expected",
    [
        ("clean", ["add", "pay"], set()),
        ("ghost", ["add", "pay"], {"orders", "stock", "cash"}),
        ("double", ["add", "pay"], {"orders", "stock", "cash"}),
        ("price", ["add", "coupon", "pay"], {"orders", "cash"}),
        ("short", ["add", "pay", "refund"], {"returned", "cash"}),
    ],
)
def test_invariants(fault, action, expected):
    db = Ledger(fault)
    for key in action:
        state = db.change(key)
    assert "成功" in state["message"]
    goal = (
        "coupon"
        if "coupon" in action
        else "refund"
        if "refund" in action
        else "checkout"
    )
    assert set(check(goal, db)) == expected


def test_payment_needs_cart():
    with pytest.raises(ValueError):
        Ledger("clean").change("pay")
