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
