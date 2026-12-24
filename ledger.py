"""A local fixture and independent invariants. Browser text never supplies expected values."""

from dataclasses import dataclass, field


@dataclass
class Ledger:
    fault: str
    cart: int = 0
    discount: int = 0
    cash: int = 500
    stock: int = 8
    orders: list[int] = field(default_factory=list)
    returned: int = 0
    calls: list[str] = field(default_factory=list)

    def change(self, action):
        self.calls.append(action)
        if action == "add" and not self.cart:
            self.cart = 1
            message = "已加入购物袋"
        elif action == "coupon" and self.cart:
            self.discount = 20
            message = "已优惠 20 元"
        elif action == "pay" and self.cart:
            if self.fault != "ghost":
                for _ in range(2 if self.fault == "double" else 1):
                    cost = 120 if self.fault == "price" else 120 - self.discount
                    self.cash -= cost
                    self.stock -= 1
                    self.orders.append(cost)
            self.cart = 0
            message = "下单成功"
        elif action == "refund" and self.orders and not self.returned:
            self.returned = self.orders[-1] - (10 if self.fault == "short" else 0)
            self.cash += self.returned
            self.stock += 1
            message = "退款成功"
        else:
            raise ValueError("Unexpected action")
        return dict(message=message, price=120 - self.discount)


def check(goal, state):
    expected = {
        "checkout": dict(cart=0, orders=[120], cash=380, stock=7, returned=0),
        "coupon": dict(cart=0, orders=[100], cash=400, stock=7, returned=0),
        "refund": dict(cart=0, orders=[120], cash=500, stock=8, returned=120),
    }[goal]
    return {
        k: {"expected": v, "actual": getattr(state, k)}
        for k, v in expected.items()
        if getattr(state, k) != v
    }


def explain(case):
    """Infer symptoms from evidence only. Never read the injected fault name."""
    db = case["ledger"]
    deltas = case["diff"]
    if case["error"]:
        return f"执行已停止。{case['error']}。表中预期是完整交易的目标，当前状态不计入账目异常。"
    if not case["ui_pass"]:
        return "未出现预期的页面提示，请检查最后一步和账本。"
    payments = db["calls"].count("pay")
    if "orders" in deltas:
        orders = deltas["orders"]
        count = len(orders["actual"])
        if count != len(orders["expected"]):
            return f"页面提示成功，支付接口调用 {payments} 次，账本写入 {count} 笔订单。预期 {len(orders['expected'])} 笔。"
        delta = sum(orders["actual"]) - sum(orders["expected"])
        return f"账本记录优惠 {db['discount']} 元，实际订单比预期{'多' if delta > 0 else '少'}收 {abs(delta)} 元。"
    if "returned" in deltas:
        r = deltas["returned"]
        delta = r["actual"] - r["expected"]
        return (
            f"页面显示退款成功，实际{'多' if delta > 0 else '少'}退 {abs(delta)} 元。"
        )
    if deltas:
        return "页面显示成功，请核对表中标出的账目差异。"
    return f"账目与预期一致。关闭弹窗 {case['recoveries']} 次，支付接口调用 {payments} 次。"
