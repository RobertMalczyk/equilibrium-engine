"""Build a self-contained viewer of the recorded choices, without re-running ticks."""

import json
from pathlib import Path

from engine.breadth import shifts
from eval.breadth import MODES, NEW, PAST, REPORT
from eval.breadth_sequence import SEQUENCE
from experiment.preference_data import ROOT, traits
from experiment.selectivity_data import records


def build(dest):
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    data["stories"] = {
        f"{name}/{i}": story
        for name in (*PAST, NEW)
        for i, story in enumerate(records(name), 1)
    }
    if list(data["stories"]) != [r["case"] for r in data["rows"]]:
        raise ValueError("the scene list has changed, rerun eval.breadth")
    data["traits"] = {n: traits(n) for n in data["profiles"]}
    sequences = json.loads(SEQUENCE.read_text(encoding="utf-8"))
    data["sequences"] = {k: v["rows"] for k, v in sequences.items()}
    for npc, values in data["traits"].items():
        for mode, (scale, separate) in MODES.items():
            shift = shifts(values, scale=scale, separate=separate)
            if list(shift) != data["shifts"][npc][mode]:
                raise ValueError("the traits have changed, rerun eval.breadth")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        template.replace("/*DATA*/", encoded), encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    build(ROOT / "build/Osobowosc-Pola.html")
