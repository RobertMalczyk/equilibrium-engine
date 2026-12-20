"""An ambiguous offer. A world outcome can only follow the NPC's own choice."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml

from engine.offers import Offer, consider
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick
from engine.yaml_io import load_persona

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/affinity"


@lru_cache(maxsize=1)
def setup():
    index = load_index(DATA / "cellar.minilm.json")
    profile = yaml.safe_load((DATA / "cellar_lutek.yaml").read_text(encoding="utf-8"))
    model = json.loads(
        (ROOT / "experiment/trajectory_fit.json").read_text(encoding="utf-8")
    )["model"]
    field = {
        **model["kernel"],
        "learning": model["learning"]["field"],
        "anchors": [
            {"name": k, "value": m["value"]} for k, m in profile["memories"].items()
        ],
    }
    config = load_persona(
        ROOT / "data/personas/lutek.yaml",
        ROOT / "calibration/defaults.yaml",
        index.overlay({"affinity_field": field}),
    )
    options = profile["options"]
    if (
        options.keys() != index.catalog["objects"].keys()
        or options.keys() & config.affinities.keys()
    ):
        raise ValueError(
            "the cup scene requires indexed perceptions without explicit ratings"
        )
    return config, options, profile["memories"]


def describe(offer: Offer, memories):
    return {
        "item": offer.item,
        "score": offer.score,
        "accept": offer.accepted,
        "memories": [
            {
                "label": memories[e.memory]["label"],
                "weight": e.weight,
                "value": e.value,
                "contribution": e.contribution,
            }
            for e in sorted(offer.evidence, key=lambda x: -abs(x.contribution))
        ],
    }


def play(steps, item="c2"):
    """Read-only previews. On replay reconstruct every decision before seeing its result."""
    config, options, memories = setup()

    def check(key):
        if not isinstance(key, str) or key not in options:
            raise ValueError("unknown cup")
        return key

    if not isinstance(steps, list) or len(steps) > 20:
        raise ValueError("expected at most twenty offers")
    rt = init_runtime(config)
    history = []
    for i, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) != {"item", "outcome"}:
            raise ValueError("expected an item and the experienced outcome, if any")
        choice = consider(rt, check(step["item"]))
        # The world cannot smuggle a consequence into a refusal. Both branches
        # take the same time. In the first tick the NPC still has no feedback.
        result = step["outcome"]
        t = 2 * i
        if choice.accepted:
            if type(result) is not int or result not in (-1, 1):
                raise ValueError("a drink must be followed by its actual outcome")
            tick(
                rt,
                t,
                RawEvent(type="food_given", t=t, item=choice.item, source="marta"),
            )
            tick(rt, t + 1, choice.outcome(t + 1, result))
        else:
            if result is not None:
                raise ValueError("no feedback after a refusal")
            tick(rt, t)
            tick(rt, t + 1)
        history.append(
            {
                "item": choice.item,
                "score": choice.score,
                "accept": choice.accepted,
                "outcome": result,
                "after": rt.affinity(choice.item),
            }
        )
    return {
        "options": [{"item": k, **v} for k, v in options.items()],
        "preview": describe(consider(rt, check(item)), memories),
        "history": history,
    }


def report():
    """Branch at the same perception, changing only the unobserved contents."""
    initial = play([])

    def scores(steps):
        return {
            option["item"]: play(steps, option["item"])["preview"]["score"]
            for option in initial["options"]
        }

    result = {"preview": initial["preview"], "initial_scores": scores([])}
    for name, signal in (("pleasant", 1), ("harmful", -1)):
        steps = []
        for _ in range(3):
            current = play(steps)["preview"]
            steps.append(
                {
                    "item": current["item"],
                    "outcome": signal if current["accept"] else None,
                }
            )
        result[name] = {
            "history": play(steps)["history"],
            # Inspect the alternatives BEFORE time advances on the third choice.
            "scores_before_third_offer": scores(steps[:2]),
        }
    return result
