"""Bundle the recorded trajectories into a standalone timeline."""

import json
from pathlib import Path

from eval.layers import OUTPUT
from experiment.preference_data import ROOT, traits


def build(path):
    report = json.loads(OUTPUT.read_text(encoding="utf-8"))
    report["traits"] = {n: traits(n) for n in report["profiles"]}
    encoded = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html.replace("/*DATA*/", encoded), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(ROOT / "build/Warstwy-pola.html")
