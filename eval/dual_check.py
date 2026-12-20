"""Additional diagnostics after opening the new test, with no search over models."""

from __future__ import annotations

import json
from statistics import median

from eval import dual_live, dual_pilot
from eval.preference_pilot import margins, runtime, stats
from experiment.dual_data import (
    FIT,
    MODES,
    ROLES,
    field_panel,
    geometry,
    load_views,
    subset,
)
from experiment.fit_preferences import fit_fields
from experiment.preference_data import HELD, KNOWN, VIEW_FIT, read_split, traits


def diagnostics():
    # Preserve the old model *and* its fitted geometry. Evaluate only on
    # fresh scenes. Also replay the combined field at 48 pairs and w=0.25.
    primary = json.loads(dual_pilot.REPORT.read_text(encoding="utf-8"))
    live = json.loads(dual_live.REPORT.read_text(encoding="utf-8"))
    fit = json.loads(FIT.read_text(encoding="utf-8"))
    views = load_views()
    current = fit["combined"]
    combo = geometry(views, "combined", current["weight"])
    bank, pairs, votes = field_panel(combo, "train", KNOWN)
    valid = field_panel(combo, "validation", KNOWN)
    old_bank, old_pairs, old_votes = read_split("train", KNOWN, True)
    assert [
        (a.removeprefix("v-"), b.removeprefix("v-")) for a, b in old_pairs
    ] == pairs[:48]
    assert votes[:48] == old_votes
    short_bank = subset(bank, [k for pair in pairs[:48] for k in pair], "memories")
    short_fit = fit_fields(
        (short_bank, pairs[:48], old_votes),
        valid,
        {name: traits(name) for name in KNOWN},
        current["personal"]["learning"],
    )
    previous = json.loads(VIEW_FIT.read_text(encoding="utf-8"))
    small = {}
    for mode, index, training, model in [
        ("action", views["action"], old_bank, previous["personal"]),
        ("combined", combo, short_bank, short_fit["personal"]),
    ]:
        world, tests, _ = field_panel(index, "fresh", ())
        small[mode] = {
            p: margins(runtime(training, world, model, p), tests) for p in HELD
        }
    held = [r for r in primary["rows"] if r["profile"] in HELD]
    compare = []
    for r in held:
        outputs = {}
        for m in small:
            outputs[m + "_48"] = small[m][r["profile"]][r["pair"] - 1]
            outputs[m + "_92"] = r["margins"][m]
        compare.append({"sign": r["sign"], "margins": outputs})
    return {
        "held_learning_curve": stats(compare),
        "combined_48_params": {
            k: short_fit["personal"][k]
            for k in ("tau", "shared_penalty", "trait_penalty")
        },
        "median_absolute_negative_shift": {
            m: {
                role: round(
                    median(
                        abs(t["scores"][role][0] - t["scores"][role][1])
                        for t in entry["runs"]
                    ),
                    8,
                )
                for role in ROLES
            }
            for m, entry in live.items()
        },
        "all_profiles": stats(
            [
                {"sign": r["sign"], "margins": {m: r["margins"][m] for m in MODES}}
                for r in primary["rows"]
            ]
        ),
    }


if __name__ == "__main__":
    print(json.dumps(diagnostics(), indent=2))
