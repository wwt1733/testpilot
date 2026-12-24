import pytest

from agent import GOALS, browser_for, run_case, sync_playwright
from planner import plan


@pytest.mark.parametrize(
    "val",
    [
        {"actions": ["pay"]},
        {"actions": ["add", "pay", "refund", "refund"]},
        {"actions": ["add", "pay", "refund"], "extra": "no"},
        None,
        {"actions": []},
    ],
)
def test_invalid_plan_safe_fallback(val):
    p = plan(GOALS["refund"], True, lambda *_: (val, 20))
    assert p.actions == ("add", "pay", "refund") and p.source != "ark"


def test_timeout():
    def bad(*a):
        raise TimeoutError()

    assert plan("测试下单", True, bad).source == "fallback-TimeoutError"


def test_unrelated():
    with pytest.raises(ValueError):
        plan("给我讲个笑话")


def test_accept():
    assert (
        plan(
            "使用满减券", True, lambda *_: ({"actions": ["add", "coupon", "pay"]}, 23)
        ).source
        == "ark"
    )


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        client = browser_for(pw)
        yield client
        client.close()


@pytest.mark.parametrize(
    "goal,fault,want",
    [
        ("refund", "short", "fail"),
        ("coupon", "price", "fail"),
        ("checkout", "ghost", "fail"),
        ("checkout", "double", "fail"),
        ("checkout", "blocked", "blocked"),
        ("coupon", "cover", "pass"),
    ],
)
def test_closed_loop(browser, goal, fault, want):
    row = run_case(browser, GOALS[goal], 1, fault)
    assert row["status"] == want and row["recoveries"] == int(fault == "cover")
    assert row["ledger"]["calls"].count("pay") == int(fault != "blocked")
    if want == "fail":
        assert row["ui_pass"] and row["diff"]
    assert len(browser.contexts) == 0
