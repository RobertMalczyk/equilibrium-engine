"""One evaluation on 12 new domains. No fitting and no estimated cue labels."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import fmean

import numpy as np

from eval.preference_pilot import margins, runtime, stats
from experiment.dual_data import (
    DOMAINS,
    FIT,
    MODES,
    field_panel,
    geometry,
    load_views,
    panel,
    subset,
)
from experiment.preference_data import HELD, KNOWN, PROFILES

REPORT = Path(__file__).with_name("dual_results.json")
SUBJECTS = tuple(d for batch in DOMAINS.values() for d in batch)


def predict(index, fit):
    bank = subset(index, index.catalog["memories"], "memories")
    world, pairs, _ = field_panel(index, "fresh", ())
    shared = margins(runtime(bank, world, fit["shared"], KNOWN[0]), pairs)
    personal = {
        n: margins(runtime(bank, world, fit["personal"], n), pairs) for n in PROFILES
    }
    return shared, personal


def loss(r, mode):
    return ((1 - r["sign"] * max(-1, min(1, r["margins"][mode]))) / 2) ** 2


def sensitivity(held):
    """Treat all scenes and both profiles in a subject as a single block."""
    rng = np.random.default_rng(817)
    draws = rng.integers(0, len(SUBJECTS), (10000, len(SUBJECTS)))
    result = {}
    for baseline in ("action", "perception", "raw", "combined_shared", "swapped"):
        gains = np.asarray(
            [
                fmean(
                    loss(r, baseline) - loss(r, "combined")
                    for r in held
                    if r["domain"] == topic
                )
                for topic in SUBJECTS
            ]
        )
        dropped = (gains.sum() - gains) / (len(gains) - 1)
        interval = np.quantile(gains[draws].mean(axis=1), [0.025, 0.975])
        result[baseline] = {
            "brier_reduction": round(float(gains.mean()), 8),
            "winning_domains": int(np.sum(gains > 0)),
            "resampled_range": [round(float(v), 8) for v in interval],
            "omit_domain_range": [
                round(float(v), 8) for v in (min(dropped), max(dropped))
            ],
        }
    return result


def evaluate():
    fit = json.loads(FIT.read_text(encoding="utf-8"))
    indexes = load_views()
    pred = {m: predict(geometry(indexes, m, fit[m]["weight"]), fit[m]) for m in MODES}
    pairs, votes = panel("fresh", PROFILES)
    rows = []
    for i, (a, b) in enumerate(pairs):
        for j, name in enumerate(PROFILES):
            methods = {"tie": 0.0}
            for m, (common, individual) in pred.items():
                methods[m + "_shared"] = common[i]
                methods[m] = individual[name][i]
            if name in HELD:
                methods["swapped"] = pred["combined"][1][HELD[1 - HELD.index(name)]][i]
            rows.append(
                {
                    "pair": i + 1,
                    "domain": SUBJECTS[i // 8],
                    "a": a,
                    "b": b,
                    "profile": name,
                    "sign": votes[i][j],
                    "margins": {k: round(v, 10) for k, v in methods.items()},
                }
            )
    held = [r for r in rows if r["profile"] in HELD]
    conflicts = [
        (a, b)
        for a, b in zip(held[::2], held[1::2], strict=True)
        if a["sign"] != b["sign"]
    ]
    return {
        "held": stats(held),
        "known": stats([r for r in rows if r["profile"] in KNOWN]),
        "by_profile": {
            name: stats([r for r in rows if r["profile"] == name]) for name in PROFILES
        },
        "by_domain": {
            d: stats([r for r in held if r["domain"] == d]) for d in SUBJECTS
        },
        "held_disagreements": {
            "n": len(conflicts),
            "both_correct": {
                m: sum(
                    all(r["margins"][m] * r["sign"] > 0 for r in pair)
                    for pair in conflicts
                )
                for m in MODES
            },
        },
        "sensitivity": sensitivity(held),
        "rows": rows,
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for group in ("held", "known", "held_disagreements", "sensitivity"):
        print(group, result[group])
