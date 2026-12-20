"""Exploratory paired differences on the supplemental test, resampling whole scenes."""

from __future__ import annotations

import json

import numpy as np

from eval.preference_pilot import REPORT
from experiment.preference_data import HELD


def load_held(variant):
    path = REPORT.with_name(f"preference_transfer_{variant}.json")
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    return {(r["pair"], r["profile"]): r for r in rows if r["profile"] in HELD}


def losses(data, method):
    def loss(row):
        prediction = np.clip(row["margins"][method], -1, 1)
        return ((prediction - row["sign"]) / 2) ** 2

    return np.array(
        [[loss(data[i, name]) for name in HELD] for i in range(1, 25)]
    ).mean(axis=1)


def sensitivity():
    raw = load_held("original")
    views = load_held("views")
    assert raw.keys() == views.keys()
    for key in raw:
        assert all(raw[key][k] == views[key][k] for k in ("a", "b", "domain", "sign"))
    rng = np.random.default_rng(591)
    # Six paired scenes per domain, both held profiles travel together.
    ids = (rng.integers(0, 6, (10000, 4, 6)) + np.arange(4)[None, :, None] * 6).reshape(
        10000, 24
    )
    result = {}
    for label, base, mode in (
        ("vs_original", raw, "personal"),
        ("vs_shared", views, "shared"),
        ("vs_swapped", views, "swapped"),
    ):
        gain = losses(base, mode) - losses(views, "personal")
        low, high = np.quantile(gain[ids].mean(axis=1), [0.025, 0.975])
        omissions = [
            float(np.delete(gain, slice(i, i + 6)).mean()) for i in range(0, 24, 6)
        ]
        result[label] = {
            "brier_reduction": round(float(gain.mean()), 6),
            "better_scenes": int(np.sum(gain > 0)),
            "worse_scenes": int(np.sum(gain < 0)),
            "resampled_range": [round(float(v), 6) for v in (low, high)],
            "omit_domain": [round(v, 6) for v in omissions],
        }
    return result


if __name__ == "__main__":
    print(json.dumps(sensitivity(), indent=2))
