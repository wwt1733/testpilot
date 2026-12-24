"""Check the checked-in evidence independently from browser execution."""

import json
from pathlib import Path

from agent import CASES, evaluate
from ledger import Ledger, check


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
