"""Train response dynamics and choose the kernel on validation histories only.

NumPy batches many candidate settings offline. The held-out evaluator independently
replays the winning field through simulation.tick and checks agreement.
"""

from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path

import numpy as np

from engine.semantic import load_index
from experiment.trajectories import DATA, digest, write_json

FIT = Path(__file__).with_name("trajectory_fit.json")
DT = 3.0  # seconds per game tick
RATES = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
HALF_LIVES = (
    1,
    2,
    4,
    6,
    8,
    12,
    16,
    24,
    48,
)  # ticks, converted to seconds at the boundary
GRID = list(product(RATES, (ticks * DT for ticks in HALF_LIVES)))
KERNELS = [
    {"tau": tau, "w0": math.exp((neutral - 1) / tau)}
    for tau, neutral in product((0.035, 0.07, 0.14, 0.28), (-0.1, 0.25, 0.45))
]
MODES = ("field", "exact", "global")


def checked(name, root=DATA):
    path = root / name
    expected = json.loads((root / "manifest.json").read_text(encoding="utf-8"))[
        "files"
    ][name]
    if digest(path) != expected:
        raise ValueError(f"{name}: data changed since freeze")
    return path


class Batch:
    """Rectangular episodes. A query at t can see only outcomes from ticks < t.

    Axes are episode, probe, query object, memory and candidate respectively.
    Trainable inputs exclude the theme, role, temperament and reference ratings.
    """

    def __init__(self, rows, index):
        self.rows = rows
        self.targets = np.asarray([r["ratings"] for r in rows])
        self.base = np.array([list(r["anchors"].values()) for r in rows])
        queries = np.array([[index.vectors[k] for k in r["items"]] for r in rows])
        anchors = np.array([[index.vectors[k] for k in r["anchors"]] for r in rows])
        self.cos = np.einsum("bqd,bad->bqa", queries, anchors).clip(-1, 1)
        self.gaps = np.diff([r["ticks"] for r in rows], axis=1)
        # Sparse replay. Every nonempty step must be followed by a probe.
        self.signals = np.zeros(self.targets[:, 1:].shape)
        for b, row in enumerate(rows):
            seen = set()
            for t, item, signal in row["events"]:
                if t in seen or t + 1 not in row["ticks"][1:] or abs(signal) > 1:
                    raise ValueError("expected one bounded outcome per observed tick")
                seen.add(t)
                self.signals[
                    b, row["ticks"].index(t + 1) - 1, row["items"].index(item)
                ] = signal

    @classmethod
    def read(cls, split, root=DATA):
        path = checked(f"{split}.jsonl", root)
        index = load_index(checked(f"{split}.minilm.json", root))
        return cls(
            [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()],
            index,
        )

    def predict(self, kernel, mode, grid):
        """Vectorized engine recurrence for one outcome per step plus idle gaps."""
        weights = np.exp((self.cos - 1) / kernel["tau"])
        weights /= weights.sum(axis=-1, keepdims=True) + kernel["w0"]
        # All controls begin at the same estimated rating for every queried object.
        initial = np.einsum("bqa,ba->bq", weights, self.base)
        if mode == "field":
            base = self.base
            credit = self.signals @ weights
        elif mode in ("exact", "global"):
            base = initial
            credit = (
                self.signals
                if mode == "exact"
                else self.signals.sum(axis=2, keepdims=True)
            )
        else:
            raise ValueError(mode)
        rates, seconds = np.asarray(grid).T
        values = base[:, :, None]
        out = np.empty((*self.signals.shape, len(grid)))
        for i in range(self.gaps.shape[1]):
            decay = 2.0 ** (-DT * self.gaps[:, i, None, None] / seconds)
            relaxed = base[:, :, None] + decay * (values - base[:, :, None])
            impulses = rates * credit[:, i, :, None]
            values = relaxed * (1 - np.abs(impulses)) + impulses
            out[:, i] = weights @ values if mode == "field" else values
        return initial, out

    def losses(self, kernel, mode, grid):
        initial, out = self.predict(kernel, mode, grid)
        change = out - initial[:, None, :, None]
        expected = self.targets[:, 1:] - self.targets[:, 0:1]
        return np.abs(change - expected[:, :, :, None]).mean(axis=(0, 1, 2))

    def replay(self, model, mode):
        if mode == "static":
            initial, _ = self.predict(model["kernel"], "field", [(0, DT)])
            return np.broadcast_to(initial[:, None, :], self.targets.shape)
        params = model["learning"][mode]
        initial, out = self.predict(
            model["kernel"], mode, [(params["rate"], params["half_life"])]
        )
        return np.concatenate([initial[:, None, :], out[:, :, :, 0]], axis=1)


def fit(root=DATA):
    train = Batch.read("train", root)
    candidates = []
    for kernel in KERNELS:
        settings = {}
        scores = {}
        for mode in MODES:
            losses = train.losses(kernel, mode, GRID)
            best = int(losses.argmin())
            rate, half = GRID[best]
            settings[mode] = {"rate": rate, "half_life": half}
            scores[mode] = round(float(losses[best]), 8)
        candidates.append({"kernel": kernel, "learning": settings, "train": scores})

    validation = Batch.read("validation", root)
    for model in candidates:
        errors = {}
        for mode in (*MODES, "static"):
            pred = validation.replay(model, mode)
            diff = pred - validation.targets
            errors[mode] = round(float(np.abs(diff[:, 1:] - diff[:, :1]).mean()), 8)
        model["validation"] = errors
    # Hold the initial state fixed across comparisons. Only the field selects the
    # shared kernel. Each control has its own dynamics fitted on train.
    winner = min(candidates, key=lambda x: x["validation"]["field"])
    return {
        "objective": "MAE of change from t=0 over all post-event and idle probes",
        "dt": DT,
        "files": {
            name: digest(root / name)
            for s in ("train", "validation")
            for name in (s + ".jsonl", s + ".minilm.json")
        },
        "model": winner,
        "selection": [
            {"kernel": c["kernel"], "validation_mae": c["validation"]["field"]}
            for c in candidates
        ],
    }


if __name__ == "__main__":
    result = fit()
    write_json(FIT, result)
    print(json.dumps(result["model"], indent=2))
