"""Bundle the fitted one-hint predictor and simulated sensory readings offline."""

import json
from pathlib import Path

from eval.human_field import OUTPUT
from experiment.human_fit import MODEL
from experiment.preference_data import ROOT


def build(dest):
    contents = {
        "inn": json.loads(OUTPUT.read_text()),
        "banks": json.loads(MODEL.read_text())["population"],
    }
    encoded = json.dumps(contents, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        template.replace("/*DATA*/", encoded), encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    build(ROOT / "build/Pole-poczatkowe.html")
