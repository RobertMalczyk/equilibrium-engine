"""Replay six choices from the Grimms' tale against the frozen object field."""

from __future__ import annotations

import json
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import yaml

from engine.affinity_field import build, resolve
from engine.offers import consider
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick
from engine.yaml_io import load_persona

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/snow_white"
REPORT = Path(__file__).with_name("snow_white_results.json")
VARIANTS = {
    "main": {},
    "static": {"learning": False},
    "no_warning": {"warning": False},
    "text_only": {"background": False},
    "long_gap": {"idle": 8},
}


def read_protocol():
    return yaml.safe_load((DATA / "protocol.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def setup():
    index = load_index(DATA / "perceptions.minilm.json")
    fit = json.loads(
        (ROOT / "experiment/trajectory_fit.json").read_text(encoding="utf-8")
    )
    # Reuse the game's clock and tick machinery. The offer API only reads the
    # replacement field. Remove all of the template persona's exact affinities.
    config = load_persona(
        ROOT / "data/personas/lutek.yaml", ROOT / "calibration/defaults.yaml"
    )
    if config.dt != fit["dt"]:
        raise ValueError("the clock must match the frozen fit")
    return index, fit["model"], config


def new_game(prior, learning):
    index, model, config = setup()
    field = {
        **model["kernel"],
        "anchors": [{"name": k, "value": v} for k, v in prior.items()],
    }
    if learning:
        field["learning"] = model["learning"]["field"]
    raw = index.overlay({"affinity_field": field})["affinity_field"]
    return init_runtime(
        replace(config, affinities={}, affinity_field=build(raw, dt=config.dt))
    )


def omit_at_read(rt, item, memory):
    """Post-hoc sensitivity. Preserve all earlier updates and renormalize retrieval."""
    field = rt.config.affinity_field
    reduced = replace(
        field,
        anchors=tuple(a for a in field.anchors if a.name != memory),
        kernel_weights=None,
        baseline=None,
    )
    return resolve(item, reduced, values=rt.affinity_values)


def probe(rt, item):
    offer = consider(rt, item)
    ranked = sorted(offer.evidence, key=lambda e: -abs(e.contribution))
    return {
        "cue": item,
        "score": round(offer.score, 8),
        "accept": offer.accepted,
        "strongest": [
            {
                "id": e.memory,
                "weight": round(e.weight, 6),
                "contribution": round(e.contribution, 6),
                "post_hoc_without": round(omit_at_read(rt, item, e.memory), 8),
            }
            for e in ranked[:3]
        ],
    }


def replay(protocol, wording, *, learning=True, warning=True, background=True, idle=0):
    """Observe the book's past between visits. Never condition on the next answer."""
    prior = dict(protocol["prior_events"])
    if background:
        prior.update(protocol["background"])
    if not warning:
        del prior["m16"]
    rt = new_game(prior, learning)
    decisions = []
    t = 0
    for visit in protocol["visits"]:
        for question in visit["decisions"]:
            output = probe(rt, wording + str(question["cue"]))
            decisions.append({**output, "book": question["accepted"]})
        if "untasted" in visit:
            control = probe(rt, wording + str(visit["untasted"]))
        if "consequence" in visit:
            # This is the narrator's record of an actual experience. A model
            # divergence does not rewrite the history used for the next forecast.
            event = visit["consequence"]
            tick(
                rt,
                t,
                RawEvent(
                    t=t,
                    type="story_outcome",
                    item=wording + str(event["cue"]),
                    context={"affinity_experience": event["signal"]},
                ),
            )
            t += 1
            for _ in range(idle):
                tick(rt, t)
                t += 1

    correct = [x["accept"] == x["book"] for x in decisions]

    def switch(before, after):
        return {
            "change": round(decisions[after]["score"] - decisions[before]["score"], 8),
            "refuse_then_accept": not decisions[before]["accept"]
            and decisions[after]["accept"],
        }

    return {
        "correct": sum(correct),
        "matching_prefix": next(
            (i for i, ok in enumerate(correct) if not ok), len(correct)
        ),
        "comb": switch(1, 2),
        "apple": switch(4, 5),
        "untasted": control,
        "tasting_effect": round(decisions[-1]["score"] - control["score"], 8),
        "decisions": decisions,
    }


def evaluate():
    protocol = read_protocol()
    answers = [d["accepted"] for v in protocol["visits"] for d in v["decisions"]]
    return {
        "source": protocol["source"],
        "count": len(answers),
        "always_accept": sum(answers),
        "always_refuse": len(answers) - sum(answers),
        "runs": {
            w: {
                name: replay(protocol, w, **params) for name, params in VARIANTS.items()
            }
            for w in "ab"
        },
    }


def main():
    report = evaluate()
    REPORT.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for w, runs in report["runs"].items():
        print(f"Text {w.upper()} | score at each choice, matches and effect of tasting")
        for name, run in runs.items():
            scores = " ".join(f"{d['score']:+.4f}" for d in run["decisions"])
            print(
                f"{name:>12}  {scores}   {run['correct']}/{report['count']}   {run['tasting_effect']:+.4f}"
            )
    print(REPORT)


if __name__ == "__main__":
    main()
