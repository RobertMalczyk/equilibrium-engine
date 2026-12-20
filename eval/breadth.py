"""Paired counterfactual reads for existing NPCs. No fitted widths or new traits."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from engine.breadth import shifts, with_breadth
from engine.credit import on_contact
from engine.offers import consider
from engine.runtime import init_runtime
from engine.selectivity import ReadFilter, context_support
from engine.semantic import combine_views
from eval.preference_pilot import runtime
from eval.selectivity_replication import CONTEXT
from experiment.credit_fit import FIT as CREDIT
from experiment.credit_fit import GATE, configure, run
from experiment.dual_data import FIT as DUAL
from experiment.dual_data import geometry, load_views, subset
from experiment.preference_data import PROFILES, traits
from experiment.selectivity_data import DEV, FRESH, MATCHED, REPLICATION, masked, world

PAST = (DEV, *FRESH, *REPLICATION, *MATCHED)
NEW = "border"
SCHEDULES = ("strong", "frequent")
MODES = {
    "fixed": (0, False),
    "threat": (0.05, False),
    "half": (0.025, True),
    "split": (0.05, True),
    "double": (0.10, True),
}
REPORT = Path(__file__).with_name("breadth_rows.json")


def profiles(name):
    data, seeds = world(name)
    support = context_support(data.perception, data.action, masked(name, data))
    params = json.loads(CREDIT.read_text())["selected"]
    params["read_filter"] = ReadFilter(support, **CONTEXT)
    fitted = json.loads(DUAL.read_text())["combined"]
    weight = fitted["weight"]
    old = geometry(load_views(), "combined", weight)
    bank = subset(old, old.catalog["memories"], "memories")
    cues = combine_views(data.perception, data.action, weight)

    def create(npc, kind):
        model = fitted[kind]
        model["learning"]["impact"] = GATE
        base = runtime(bank, cues, model, npc)
        return configure(base.config, data, params, seeds)

    shared = create(PROFILES[0], "shared")
    personal = {n: create(n, "personal") for n in PROFILES}
    return data, shared, personal


def scores(rt, keys):
    offers = [consider(rt, k) for k in keys]
    if any(o.source != "learned" or o.accepted != (o.score > 0) for o in offers):
        raise AssertionError("unexpected path or choice")
    return [o.score for o in offers]


def replay(state, configs, keys):
    # The exact same post-tick state is reused. Only negative read weights change.
    return {
        mode: [scores(replace(state, config=cfg), keys) for cfg in group]
        for mode, group in configs.items()
    }


def simulate(name):
    data, shared, personal = profiles(name)
    for case in data.cases:
        keys = case.probes
        common = on_contact(init_runtime(shared), case.source)
        if set(keys) & set(common.config.affinity_field.credit.landmarks):
            raise AssertionError("probe received credit")
        credit = common.config.affinity_field.credit
        observation = case.observation
        attributed = (
            0 if credit.contrast(case.source, observation) > credit.threshold else 1
        )
        row = {
            "case": case.name,
            "attributed": attributed,
            "shared": [scores(common, keys)] * len(PROFILES),
            "personal": [],
        }
        originals = {
            s: run(common.config, case.source, observation, s) for s in SCHEDULES
        }
        controlled = {
            mode: [
                with_breadth(
                    replace(common.config, traits=base.traits),
                    scale=scale,
                    separate=sep,
                )
                for base in personal.values()
            ]
            for mode, (scale, sep) in MODES.items()
        }
        for s in SCHEDULES:
            row[s] = {
                "shared": replay(originals[s], controlled, keys),
                "personal": {m: [] for m in MODES},
            }
        for base in personal.values():
            start = on_contact(init_runtime(base), case.source)
            row["personal"].append(scores(start, keys))
            variants = {
                m: with_breadth(start.config, scale=scale, separate=sep)
                for m, (scale, sep) in MODES.items()
            }
            for s in SCHEDULES:
                rt = run(start.config, case.source, observation, s)
                if (
                    rt.affinity_values != originals[s].affinity_values
                    or rt.affinity_pending != originals[s].affinity_pending
                ):
                    raise AssertionError(
                        "personal history differs from the shared exposure"
                    )
                for m, cfg in variants.items():
                    row[s]["personal"][m].append(scores(replace(rt, config=cfg), keys))
        yield row


def evaluate():
    rows = []
    for group in (*PAST, NEW):
        rows.extend(simulate(group))
        print(group, len(rows), flush=True)
    offsets = {
        n: {
            m: shifts(traits(n), scale=sc, separate=sep)
            for m, (sc, sep) in MODES.items()
        }
        for n in PROFILES
    }
    return {"profiles": PROFILES, "shifts": offsets, "rows": rows}


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
