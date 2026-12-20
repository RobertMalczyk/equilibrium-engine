"""Calibrate observation contrast and spatial reach on development scenes only."""

from __future__ import annotations

import json
from dataclasses import replace
from statistics import fmean

from engine.credit import with_credit
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import combine_views
from engine.simulation import tick
from eval.preference_pilot import runtime
from experiment.credit_data import panel
from experiment.dual_data import FIT as PREVIOUS
from experiment.dual_data import geometry, load_views, subset
from experiment.preference_data import KNOWN

FIT = PREVIOUS.with_name("credit_fit.json")
GATE = {"threshold": 0.5, "half_life": 12}
SCHEDULES = {
    "strong": (1.0, (0,)),
    "frequent": (0.2, (0, 1, 2, 3)),
    "rare": (0.2, (0, 10, 20, 30)),
    "weak": (0.2, (0,)),
    "quiet": (0.0, (0,)),
    "good": (1.0, (0,)),
}


def initial(data, names):
    fit = json.loads(PREVIOUS.read_text(encoding="utf-8"))["combined"]
    model = fit["personal"]
    model["learning"]["impact"] = GATE
    old = geometry(load_views(), "combined", fit["weight"])
    bank = subset(old, old.catalog["memories"], "memories")
    world = combine_views(data.perception, data.action, fit["weight"])
    return {name: runtime(bank, world, model, name).config for name in names}


def configure(config, data, params, landmarks=None):
    if landmarks is None:
        landmarks = tuple(c.source for c in data.cases)
    return replace(
        config,
        affinity_field=with_credit(
            config.affinity_field,
            data.perception,
            data.action,
            data.observations,
            landmarks,
            **params,
        ),
    )


def run(config, source, observation, schedule):
    """Controlled exposure, independent of how much the character likes the source."""
    rt = init_runtime(config)
    impact, times = SCHEDULES[schedule]
    context = {
        "affinity_experience": 1 if schedule == "good" else -1,
        "affinity_impact": impact,
    }
    if observation is not None:
        context["affinity_observation"] = observation
    for t in range(times[-1] + 1):
        event = (
            RawEvent(type="offer_result", t=t, item=source, context=context)
            if impact and t in times
            else None
        )
        tick(rt, t, event)
    return rt


def drops(rt, start, probes):
    return [start.affinity(key) - rt.affinity(key) for key in probes]


def select():
    data = panel()
    config = initial(data, KNOWN[:1])[KNOWN[0]]
    start = init_runtime(config)
    spec = {"temperature": 0.05, "neutral_cosine": 0.4, "threshold": 0}
    credit = configure(config, data, spec).affinity_field.credit
    contrasts = [
        (credit.contrast(case.source, obs), side == 0)
        for case in data.cases
        for side, obs in enumerate(case.observations)
    ]
    candidates = [i / 100 for i in range(-25, 26)]

    # Maximize the number of correctly routed consequences, favor a small offset.
    def score(t):
        return sum((c > t) == physical for c, physical in contrasts), -abs(t)

    spec["threshold"] = max(candidates, key=score)
    trials = []
    for independent in (False, True):
        levels = (0.30, 0.35, 0.40, 0.50, 0.60)
        for temperature, neutral, action in (
            (t, c, a)
            for t in (0.035, 0.06)
            for c in levels
            for a in (levels if independent else (None,))
        ):
            params = {
                **spec,
                "temperature": temperature,
                "neutral_cosine": neutral,
                "independent": independent,
                "action_cosine": action,
            }
            cfg = configure(config, data, params)
            margins, far = [], []
            for case in data.cases:
                for side, obs in enumerate(case.observations):
                    for schedule in ("strong", "frequent"):
                        rt = run(cfg, case.source, obs, schedule)
                        change = drops(rt, start, case.probes)
                        margins.append(change[side] - change[1 - side])
                        far.append(abs(change[2]))
            trials.append(
                {
                    "params": params,
                    "directed": sum(x >= 0.02 for x in margins),
                    "safe": sum(x <= 0.02 for x in far),
                    "total": len(far),
                    "mean_margin": round(fmean(margins), 9),
                }
            )
    best = max(
        trials,
        key=lambda t: (
            t["safe"] / t["total"] >= 0.95,
            t["directed"],
            t["safe"],
            t["mean_margin"],
        ),
    )
    return {
        "selected": best["params"],
        "routing_before": score(0)[0],
        "routing_after": score(spec["threshold"])[0],
        "observations": len(contrasts),
        "trials": trials,
    }


if __name__ == "__main__":
    result = select()
    FIT.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(result)
