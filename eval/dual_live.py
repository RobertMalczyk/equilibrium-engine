"""Inject a single world consequence and measure generalization on untried cues."""

from __future__ import annotations

import json
from pathlib import Path
from statistics import fmean

from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from eval.preference_pilot import runtime
from experiment.dual_data import FIT, ROLES, geometry, load_views, read_yaml, subset
from experiment.preference_data import HELD

REPORT = Path(__file__).with_name("dual_live_results.json")


def effects(config, keys, signal):
    # This is a controlled exposure. We do not infer consent or preference
    # from a simulated outcome, and do not give credit to alternative actions.
    state = init_runtime(config)
    event = (
        RawEvent(
            type="experienced",
            t=0,
            item=keys[0],
            context={"affinity_experience": signal},
        )
        if signal
        else None
    )
    tick(state, 0, event)
    return [state.affinity(k) for k in keys]


def measure(index, model):
    themes = read_yaml("probes")
    bank = subset(index, index.catalog["memories"], "memories")
    groups = {theme: [f"{theme}-{role}" for role in ROLES] for theme in themes}
    world = subset(index, [k for keys in groups.values() for k in keys], "objects")
    runs = []
    for name in HELD:
        rt = runtime(bank, world, model, name)
        for theme, keys in groups.items():
            quiet = effects(rt.config, keys, 0)
            if quiet != [rt.affinity(key) for key in keys]:
                raise ValueError("silent step drifted from initial state")
            scores = {}
            for role, before, bad, good in zip(
                ROLES,
                quiet,
                effects(rt.config, keys, -1),
                effects(rt.config, keys, 1),
                strict=True,
            ):
                if not bad <= before <= good:
                    raise ValueError("unexpected sign of learned change")
                scores[role] = [round(v, 10) for v in (before, bad, good)]
            runs.append({"profile": name, "theme": theme, "scores": scores})
    means = {}
    for role in ROLES:
        values = [r["scores"][role] for r in runs]
        means[role] = round(fmean(abs(bad - before) for before, bad, _ in values), 9)
    return {"mean_absolute_negative_shift": means, "runs": runs}


def evaluate():
    fit = json.loads(FIT.read_text(encoding="utf-8"))
    indexes = load_views()
    return {
        mode: measure(
            geometry(indexes, mode, fit[mode]["weight"]), fit[mode]["personal"]
        )
        for mode in ("perception", "action", "combined")
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for mode, scores in result.items():
        print(mode, scores["mean_absolute_negative_shift"])
