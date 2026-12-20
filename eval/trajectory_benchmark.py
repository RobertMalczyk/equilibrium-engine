"""Evaluate the frozen fit on held-out histories and separately authored RPG stories."""

from __future__ import annotations

import json
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

from engine.affinity_field import build
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick
from engine.yaml_io import load_persona
from experiment.fit_trajectories import DT, FIT, MODES, Batch, checked
from experiment.trajectories import ROLES, digest, key, write_json

ROOT = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("trajectory_results.json")
METHODS = (*MODES, "static")


@lru_cache(maxsize=1)
def persona():
    return load_persona(
        ROOT / "data/personas/lutek.yaml", ROOT / "calibration/defaults.yaml"
    )


def engine_replay(index, model, anchors, events, items, times):
    """No reference labels or script metadata. Advance through every idle tick."""
    config = persona()
    if config.dt != DT:
        raise ValueError("the simulation clock differs from training")
    profile = {
        **model["kernel"],
        "learning": model["learning"]["field"],
        "anchors": [{"name": k, "value": v} for k, v in anchors.items()],
    }
    raw = index.overlay({"affinity_field": profile})["affinity_field"]
    field = build(raw, dt=config.dt)
    rt = init_runtime(replace(config, affinity_field=field, affinities={}))
    tape = {
        t: RawEvent(
            type="activity_result", t=t, item=item, context={"affinity_experience": x}
        )
        for t, item, x in events
    }
    predicted = []
    t = 0
    for now in times:
        while t < now:
            tick(rt, t, tape.get(t))
            t += 1
        predicted.append([rt.affinity(k) for k in items])
    return predicted


def predictions(batch, index, model):
    # Report actual game results. A divergence in the optimizer is a hard error.
    live = np.array(
        [
            engine_replay(
                index, model, row["anchors"], row["events"], row["items"], row["ticks"]
            )
            for row in batch.rows
        ]
    )
    outputs = {mode: batch.replay(model, mode) for mode in METHODS}
    np.testing.assert_allclose(live, outputs["field"], rtol=0, atol=1e-12)
    return {**outputs, "field": live}


def mean(x):
    return round(float(np.mean(x)), 6)


def reversal_pairs(batch, pred):
    """Compare the two histories immediately after the final experience."""
    groups = {}
    for i, row in enumerate(batch.rows):
        if row["script"] == "reversal":
            groups.setdefault(row["id"].rsplit("-", 1)[0], []).append(i)
    correct = ties = 0
    for a, b in groups.values():
        row = batch.rows[a]
        end = row["ticks"].index(row["events"][-1][0] + 1)
        expected = batch.targets[a, end, 0] - batch.targets[b, end, 0]
        observed = pred[a, end, 0] - pred[b, end, 0]
        if abs(observed) <= 1e-12:
            ties += 1
        elif observed * expected > 0:
            correct += 1
    return {"correct": correct, "ties": ties, "pairs": len(groups)}


def metrics(batch, pred):
    residual = pred - batch.targets
    error = np.abs(residual[:, 1:] - residual[:, :1])

    def grouped(column):
        labels = np.array([row[column] for row in batch.rows])
        return {k: mean(error[labels == k]) for k in sorted(set(labels))}

    return {
        "change_mae": mean(error),
        "initial_mae": mean(np.abs(residual[:, 0])),
        "post_rating_mae": mean(np.abs(residual[:, 1:])),
        "role": {k: mean(error[:, :, i]) for i, k in enumerate(ROLES)},
        "script": grouped("script"),
        "temperament": grouped("temperament"),
        "theme": grouped("theme"),
        "after_outcomes": mean(error[:, :-2]),
        "after_8_idle": mean(error[:, -2]),
        "after_24_idle": mean(error[:, -1]),
        "reversal_order": reversal_pairs(batch, pred),
    }


def direction(change):
    if change > 0.05:
        return "up"
    if change < -0.05:
        return "down"
    return "stable"


def challenge(model):
    stories = yaml.safe_load(checked("challenge.yaml").read_text(encoding="utf-8"))
    index = load_index(checked("challenge.minilm.json"))
    checks = []
    for story in stories:
        objects = {name: key(text) for name, text in story["objects"].items()}
        events = [
            [e["tick"], objects[e["item"]], e["outcome"]] for e in story["events"]
        ]
        last = max(c["after"] for c in story["checks"])
        times = list(range(last + 1))
        row = {
            "anchors": {key(m["text"]): m["value"] for m in story["memories"]},
            "events": events,
            "items": list(objects.values()),
            "ticks": times,
            # No numeric judgments for these stories. Only the shape is used.
            "ratings": np.zeros((len(times), len(objects))),
        }
        outputs = predictions(Batch([row], index), index, model)
        for check in story["checks"]:
            item = check["item"]
            i = list(objects).index(item)
            a, b = check["before"], check["after"]
            change = {m: out[0, b, i] - out[0, a, i] for m, out in outputs.items()}
            checks.append(
                {
                    "story": story["id"],
                    "item": item,
                    "ticks": [a, b],
                    "expected": check["direction"],
                    "unseen": all(k != objects[item] or t >= b for t, k, x in events),
                    "field_change": round(float(change["field"]), 6),
                    "observed": {m: direction(d) for m, d in change.items()},
                }
            )

    def score(subset):
        return {
            "n": len(subset),
            **{
                mode: sum(c["expected"] == c["observed"][mode] for c in subset)
                for mode in METHODS
            },
        }

    return {
        "stories": len(stories),
        "all": score(checks),
        **{
            d: score([c for c in checks if c["expected"] == d])
            for d in ("up", "down", "stable")
        },
        "unseen_directional": score(
            [c for c in checks if c["unseen"] and c["expected"] != "stable"]
        ),
        "checks": checks,
    }


def evaluate():
    fit = json.loads(FIT.read_text(encoding="utf-8"))
    if fit["dt"] != DT or any(
        digest(checked(name)) != sha for name, sha in fit["files"].items()
    ):
        raise ValueError("training data or clock changed, refit first")
    batch = Batch.read("test")
    index = load_index(checked("test.minilm.json"))
    outputs = predictions(batch, index, fit["model"])
    return {
        "fit_sha256": digest(FIT),
        "manifest_sha256": digest(checked("test.jsonl").parent / "manifest.json"),
        "histories": len(batch.rows),
        "test": {mode: metrics(batch, pred) for mode, pred in outputs.items()},
        "challenge": challenge(fit["model"]),
    }


if __name__ == "__main__":
    result = evaluate()
    write_json(REPORT, result)
    for name, scores in result["test"].items():
        print(
            f"{name:>8}  change MAE {scores['change_mae']:.5f}   post rating MAE {scores['post_rating_mae']:.5f}"
        )
    print("Story judgments correct", result["challenge"]["all"])
    print(REPORT)
