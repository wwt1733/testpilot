"""Bounded observe -> select -> act -> verify on an isolated Playwright origin."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from playwright.sync_api import sync_playwright

from ledger import Ledger, check
from planner import GOALS, LABELS, plan

ROOT = Path(__file__).resolve().parent
STORE = "https://shop.invalid/"
CASES = {
    "checkout": ["clean", "cover", "ghost", "double", "blocked"],
    "refund": ["clean", "cover", "short", "blocked"],
    "coupon": ["clean", "cover", "price", "ghost", "blocked"],
}


class State(TypedDict):
    idx: int
    recoveries: int
    visible: list[str]
    action: str
    error: str
    traces: list[dict]
    result: dict


def browser_for(pw):
    for name in ["chrome", "msedge", None]:
        try:
            return pw.chromium.launch(
                channel=name, headless=True, args=["--disable-background-networking"]
            )
        except Exception:
            if name is None:
                raise


def run_case(browser, task, variant, fault, shots=None, cloud=False):
    proposal = plan(task, cloud)
    goal = proposal.goal
    if variant not in (0, 1, 2) or fault not in CASES[goal]:
        raise ValueError("Unknown layout or test case")
    db = Ledger(fault)
    context = browser.new_context(
        viewport={"width": 900, "height": 500}, service_workers="block"
    )
    page = context.new_page()
    page.set_default_timeout(3500)

    def route(r):
        if r.request.url == STORE and r.request.method == "GET":
            r.fulfill(path=ROOT / "store.html", content_type="text/html; charset=utf-8")
        elif r.request.url == STORE + "change" and r.request.method == "POST":
            r.fulfill(json=db.change(r.request.post_data))
        else:
            r.abort()

    context.route("**/*", route)
    page.add_init_script(
        "window.scenario="
        + json.dumps(
            dict(
                labels=LABELS,
                variant=variant,
                cover=fault == "cover",
                blocked="pay" if fault == "blocked" else None,
            )
        )
        + ";"
    )

    def snapshot(num):
        if not shots:
            return None
        name = f"{goal}-{variant}-{fault}-{num}.jpg"
        shots.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(shots / name), quality=78, type="jpeg")
        return name

    def observe(s):
        if s["idx"] >= len(proposal.actions):
            return {"action": "verify"}
        scope = (
            page.locator("dialog[open]")
            if page.locator("dialog[open]").count()
            else page.locator("#actions")
        )
        buttons = scope.get_by_role("button").all_text_contents()
        action = proposal.actions[s["idx"]]
        if set(LABELS["dismiss"]) & set(buttons) and s["recoveries"] < 1:
            action = "dismiss"
        if not set(LABELS[action]) & set(buttons):
            return {
                "action": "verify",
                "visible": buttons,
                "error": "未找到操作 · " + action,
            }
        return {"action": action, "visible": buttons}

    def act(s):
        action = s["action"]
        label = next(label for label in s["visible"] if label in LABELS[action])
        item = page.get_by_role("button", name=label, exact=True)
        if action == "dismiss":
            item.click()
        else:
            with page.expect_response(lambda r: r.url == STORE + "change"):
                item.click()
            page.wait_for_function(
                "txt => document.querySelector('output').innerText === txt",
                arg={
                    "add": "已加入购物袋",
                    "pay": "下单成功",
                    "refund": "退款成功",
                    "coupon": "已优惠 20 元",
                }[action],
            )
        event = dict(
            action=action,
            button=label,
            observed=s["visible"],
            message=page.locator("output").inner_text(),
            shot=snapshot(len(s["traces"])),
        )
        return {
            "idx": s["idx"] + int(action != "dismiss"),
            "recoveries": s["recoveries"] + int(action == "dismiss"),
            "traces": s["traces"] + [event],
        }

    def verify(s):
        expected = "退款成功" if goal == "refund" else "下单成功"
        ui = page.locator("output").inner_text() == expected
        diff = check(goal, db)
        status = "blocked" if s["error"] else "pass" if ui and not diff else "fail"
        evidence = None
        if shots and s["error"]:
            evidence = snapshot("blocked")
        return {
            "result": dict(
                goal=goal,
                task=task,
                variant=variant,
                fault=fault,
                planner=proposal.source,
                tokens=proposal.tokens,
                status=status,
                ui_pass=ui,
                diff=diff,
                ledger=asdict(db),
                error=s["error"],
                recoveries=s["recoveries"],
                steps=s["traces"],
                terminal=evidence,
            )
        }

    graph = StateGraph(State)
    graph.add_node("observe", observe)
    graph.add_node("act", act)
    graph.add_node("verify", verify)
    graph.add_edge(START, "observe")
    graph.add_conditional_edges(
        "observe",
        lambda s: "verify" if s["action"] == "verify" else "act",
        ["act", "verify"],
    )
    graph.add_edge("act", "observe")
    graph.add_edge("verify", END)
    try:
        page.goto(STORE)
        return graph.compile().invoke(
            dict(idx=0, recoveries=0, traces=[], error=""), {"recursion_limit": 14}
        )["result"]
    finally:
        context.close()


def suite(out):
    results = []
    with sync_playwright() as pw:
        browser = browser_for(pw)
        try:
            for goal, faults in CASES.items():
                for variant in range(3):
                    for fault in faults:
                        case = run_case(
                            browser, GOALS[goal], variant, fault, out / "frames"
                        )
                        results.append(case)
        finally:
            browser.close()
    return results


def evaluate(cases):
    def truth(c):
        if c["fault"] == "blocked":
            return "blocked"
        if c["fault"] in ("clean", "cover"):
            return "pass"
        return "fail"

    return {
        "runs": len(cases),
        "pass": sum(c["status"] == "pass" for c in cases),
        "blocked": sum(c["status"] == "blocked" for c in cases),
        "faults": sum(truth(c) == "fail" for c in cases),
        "ui_false_pass": sum(truth(c) == "fail" and c["ui_pass"] for c in cases),
        "ledger_false_pass": sum(
            truth(c) == "fail" and c["status"] == "pass" for c in cases
        ),
        "dismissed": sum(c["recoveries"] for c in cases),
        "mismatched": [
            [c["goal"], c["variant"], c["fault"]]
            for c in cases
            if c["status"] != truth(c)
        ],
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", action="store_true")
    ap.add_argument(
        "--live", action="store_true", help="one Ark call for a synthetic task"
    )
    ap.add_argument("--goal", choices=list(GOALS), default="refund")
    ap.add_argument("--variant", type=int, default=0)
    ap.add_argument("--fault", default="cover")
    ap.add_argument("--out", type=Path, default=ROOT / "runs")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.suite:
        if args.live:
            ap.error("Suite is always offline")
        rows = suite(args.out)
        summary = evaluate(rows)
        (args.out / "report.json").write_text(
            json.dumps(dict(summary=summary, cases=rows), ensure_ascii=False, indent=2),
            "utf8",
        )
        print(summary)
        if summary["mismatched"]:
            raise SystemExit(1)
    else:
        with sync_playwright() as pw:
            b = browser_for(pw)
            try:
                row = run_case(
                    b,
                    GOALS[args.goal],
                    args.variant,
                    args.fault,
                    args.out / "frames",
                    args.live,
                )
            finally:
                b.close()
        (args.out / "last.json").write_text(
            json.dumps(row, ensure_ascii=False, indent=2), "utf8"
        )
        print(row)
