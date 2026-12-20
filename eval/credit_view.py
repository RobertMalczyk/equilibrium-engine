"""Build a self-contained Polish decision explorer from recorded engine traces."""

import json
from pathlib import Path

from eval.credit_contact import REPORT
from experiment.credit_data import FOLLOWUPS, TEST, read
from experiment.preference_data import ROOT


def build(path):
    runs = json.loads(REPORT.read_text(encoding="utf-8"))
    stories = {
        f"{group}/{i}": row
        for group in (*TEST, *FOLLOWUPS)
        for i, row in enumerate(read(group), 1)
    }
    data = json.dumps(
        {"runs": runs, "stories": stories}, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html.replace("/*DATA*/", data), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(ROOT / "build/Affinity-Field.html")
