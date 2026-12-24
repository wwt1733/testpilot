"""Map a request to a bounded store workflow. No unrestricted browser commands."""

from dataclasses import dataclass

from ark import complete

GOALS = {
    "checkout": "验证普通下单，确保只生成一笔原价订单",
    "coupon": "检查满减券生效后再结算的应付金额",
    "refund": "先购买商品，再申请全额退款并核对余额",
}
CHECKS = {
    "checkout": ("add", "pay"),
    "coupon": ("add", "coupon", "pay"),
    "refund": ("add", "pay", "refund"),
}
LABELS = {
    "add": ("放入购物袋", "加入购物车", "选购一件"),
    "pay": ("提交订单", "立即支付", "确认购买"),
    "coupon": ("使用优惠券", "抵扣 20 元", "应用满减"),
    "refund": ("全额退款", "退回款项", "申请退款"),
    "dismiss": ("关闭提示", "稍后再说", "继续购物"),
}


@dataclass(frozen=True)
class Plan:
    goal: str
    actions: tuple
    source: str
    tokens: int | None = None


def rules(text):
    if any(x in text for x in ["退款", "退货", "退回", "退钱"]):
        return "refund"
    if any(x in text for x in ["优惠", "抵扣", "折扣", "券", "满减"]):
        return "coupon"
    if any(x in text for x in ["订单", "结算", "支付", "购物", "购买", "付款", "下单"]):
        return "checkout"
    raise ValueError("请说明要验证下单、优惠券还是退款。")


def plan(text, cloud=False, ask=complete):
    goal = rules(text)
    steps = CHECKS[goal]
    if not cloud:
        return Plan(goal, steps, "rules")
    try:
        obj, tokens = ask(
            '为单件商品测试规划动作。add 加购，coupon 用券，pay 下单，refund 退款。返回 {"actions":["add", ...]}，仅包含必要动作，每个最多一次。',
            {"task": text},
        )
        if set(obj) != {"actions"} or obj["actions"] != list(steps):
            return Plan(goal, steps, "rejected", tokens)
        return Plan(goal, tuple(obj["actions"]), "ark", tokens)
    except Exception as exc:
        return Plan(goal, steps, "fallback-" + type(exc).__name__)


if __name__ == "__main__":
    import argparse
    import dataclasses
    import json

    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true", help="Send one synthetic task to Ark")
    a = p.parse_args()
    print(
        json.dumps(
            dataclasses.asdict(plan(GOALS["refund"], a.live)), ensure_ascii=False
        )
    )
