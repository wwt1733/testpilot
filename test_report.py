"""Check the checked-in evidence independently from browser execution."""

import json
from pathlib import Path

from agent import CASES, evaluate
from ledger import Ledger, check, explain


def test_report():
    sample = Path(__file__).parent / "sample"
    report = json.loads((sample / "report.json").read_text("utf8"))
    cases = report["cases"]
    expected = {(g, v, f) for g, fs in CASES.items() for v in range(3) for f in fs}
    assert len(expected) == len(cases)
    assert {(r["goal"], r["variant"], r["fault"]) for r in cases} == expected
    assert evaluate(cases) == report["summary"]
    assert not report["summary"]["mismatched"]
    for r in cases:
        assert r["diff"] == check(r["goal"], Ledger(**r["ledger"]))
        assert [s["action"] for s in r["steps"] if s["action"] != "dismiss"] == r[
            "ledger"
        ]["calls"]
        for name in [s["shot"] for s in r["steps"]] + [r["terminal"]]:
            if name:
                assert (sample / "frames" / name).read_bytes().startswith(b"\xff\xd8")


def test_explain_uses_observations_not_labels():
    case = json.loads((Path(__file__).parent / "sample/last.json").read_text("utf8"))
    del case["fault"]
    del case["ledger"]["fault"]
    assert "多收 20 元" in explain(case)
    case["diff"]["orders"]["actual"] = [107]
    assert "多收 7 元" in explain(case)
    case["diff"]["orders"]["actual"] = [100, 100]
    assert "写入 2 笔订单" in explain(case)
