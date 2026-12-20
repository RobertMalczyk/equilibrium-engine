"""Lock all dual-view settings on the same development data before testing."""

from __future__ import annotations

import json

from experiment.dual_data import FIT, MODES, field_panel, geometry, load_views
from experiment.fit_preferences import fit_fields
from experiment.preference_data import KNOWN, ROOT, traits

MIXES = (0.25, 0.5, 0.75)


def train():
    views = load_views()
    profiles = {name: traits(name) for name in KNOWN}
    learning = json.loads(
        (ROOT / "experiment/trajectory_fit.json").read_text(encoding="utf-8")
    )["model"]["learning"]["field"]
    result = {}
    for mode in MODES:
        candidates = []
        for w in MIXES if mode == "combined" else (None,):
            index = geometry(views, mode, w)
            fit = fit_fields(
                field_panel(index, "train", KNOWN),
                field_panel(index, "validation", KNOWN),
                profiles,
                learning,
            )
            candidates.append(
                {"weight": w, "personal": fit["personal"], "shared": fit["shared"]}
            )
        best = min(candidates, key=lambda row: row["personal"]["validation_brier"])
        result[mode] = {
            **best,
            "selection": [
                [r["weight"], r["personal"]["validation_brier"]] for r in candidates
            ],
        }
    return result


if __name__ == "__main__":
    result = train()
    FIT.write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for mode, row in result.items():
        print(
            mode,
            row["selection"],
            "selected:",
            row["weight"],
            "shared:",
            row["shared"]["validation_brier"],
            "tau:",
            row["personal"]["tau"],
        )
