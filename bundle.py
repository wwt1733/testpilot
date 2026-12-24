"""Bundle the checked-in synthetic example for file:// viewing without a web server."""

import json
from pathlib import Path

from ledger import explain

ROOT = Path(__file__).resolve().parent
NAMES = ("report", "last")


def build():
    sample = ROOT / "sample"
    data = {k: json.loads((sample / f"{k}.json").read_text("utf8")) for k in NAMES}
    for row in [*data["report"]["cases"], data["last"]]:
        row["diagnosis"] = explain(row)
    payload = (
        "window.recording="
        + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
            "<", r"\u003c"
        )
        + ";\n"
    )
    (sample / "recording.js").write_text(payload, "utf8", newline="\n")


if __name__ == "__main__":
    build()
