"""Evaluate the frozen model through the real game API. No fitting or encoder required."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import fmean

from engine.preference import learned_overlay
from engine.runtime import init_runtime
from engine.yaml_io import load_persona
from experiment.preference_data import (
    FIT,
    HELD,
    KNOWN,
    PROFILES,
    ROOT,
    read_split,
    traits,
)

REPORT = Path(__file__).with_name("preference_results.json")
DOMAINS = ("boat", "animals", "performance", "wine")


def runtime(bank, world, model, name, values=None):
    overrides = learned_overlay(
        bank, world, model, traits(name) if values is None else values
    )
    cfg = load_persona(
        ROOT / "data/personas" / f"{name}.yaml",
        ROOT / "calibration/defaults.yaml",
        overrides,
    )
    if set(world.catalog["objects"]) & cfg.affinities.keys():
        raise ValueError("the benchmark must not hit exact overrides")
    return init_runtime(cfg)


def nearest(bank, training, votes, world, pairs):
    """Cosine between pair differences. The nearest reversed example votes oppositely."""

    def contrast(index, a, b):
        vector = [
            x - y for x, y in zip(index.vectors[a], index.vectors[b], strict=True)
        ]
        length = math.hypot(*vector)
        return [v / length for v in vector]

    directions = [contrast(bank, *p) for p in training]
    result = []
    for pair in pairs:
        query = contrast(world, *pair)
        similarity = [
            math.fsum(x * y for x, y in zip(query, d, strict=True)) for d in directions
        ]
        best = max(range(len(similarity)), key=lambda i: abs(similarity[i]))
        result.append(fmean(votes[best]) * (1 if similarity[best] >= 0 else -1))
    return result


def margins(rt, pairs):
    return [rt.affinity(a) - rt.affinity(b) for a, b in pairs]


def stats(rows):
    measures = {}
    for mode in rows[0]["margins"]:
        signed = [r["margins"][mode] * r["sign"] for r in rows]
        correct = sum(d > 0 for d in signed)
        ties = signed.count(0)
        measures[mode] = {
            "brier": round(
                fmean(((max(-1, min(1, d)) - 1) / 2) ** 2 for d in signed), 9
            ),
            "correct": correct,
            "ties": ties,
            "accuracy": round((correct + ties / 2) / len(rows), 6),
        }
    return {"n": len(rows), "methods": measures}


def evaluate():
    fit = json.loads(FIT.read_text(encoding="utf-8"))
    bank, training, votes = read_split("train", KNOWN)
    world, pairs, labels = read_split("test", PROFILES)
    if set(world.vectors) & set(bank.vectors):
        raise ValueError("training and test must be disjoint")
    close = nearest(bank, training, votes, world, pairs)
    shared = margins(runtime(bank, world, fit["shared"], KNOWN[0]), pairs)
    mean = margins(
        runtime(bank, world, fit["personal"], KNOWN[0], fit["personal"]["mean"]), pairs
    )
    individual = {
        name: margins(runtime(bank, world, fit["personal"], name), pairs)
        for name in PROFILES
    }
    rows = []
    for i, (a, b) in enumerate(pairs):
        for j, name in enumerate(PROFILES):
            methods = {
                "tie": 0.0,
                "nearest": close[i],
                "shared": shared[i],
                "mean": mean[i],
                "personal": individual[name][i],
            }
            if name in HELD:
                methods["swapped"] = individual[HELD[1 - HELD.index(name)]][i]
            rows.append(
                {
                    "pair": i + 1,
                    "a": a,
                    "b": b,
                    "domain": DOMAINS[i // 5],
                    "profile": name,
                    "sign": labels[i][j],
                    "margins": {k: round(v, 10) for k, v in methods.items()},
                }
            )
    held = [r for r in rows if r["profile"] in HELD]
    known = [r for r in rows if r["profile"] in KNOWN]
    # The order of rows within each pair is the order of PROFILES.
    conflicts = [
        (a, b)
        for a, b in zip(held[::2], held[1::2], strict=True)
        if a["sign"] != b["sign"]
    ]
    return {
        "held": stats(held),
        "known": stats(known),
        "held_domains": {
            d: stats([r for r in held if r["domain"] == d]) for d in DOMAINS
        },
        "profiles": {
            p: stats([r for r in rows if r["profile"] == p]) for p in PROFILES
        },
        "disagreements": {
            "n_pairs": len(conflicts),
            "both_right": sum(
                all(r["margins"]["personal"] * r["sign"] > 0 for r in pair)
                for pair in conflicts
            ),
            "ordered": sum(
                a["sign"] * (a["margins"]["personal"] - b["margins"]["personal"]) > 0
                for a, b in conflicts
            ),
            "opposite_predictions": sum(
                a["margins"]["personal"] * b["margins"]["personal"] < 0
                for a, b in conflicts
            ),
        },
        "rows": rows,
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for group in ("held", "known", "disagreements"):
        print(group, result[group])
    for name, row in result["held_domains"].items():
        print(name, row["methods"]["shared"], row["methods"]["personal"])
