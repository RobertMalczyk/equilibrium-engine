"""Calibrate read-only attenuation on the valley. Keep past paired decisions as guards."""

from __future__ import annotations

import json
from dataclasses import replace
from statistics import fmean

from engine.credit import on_contact
from engine.runtime import init_runtime
from engine.selectivity import ReadFilter, context_support
from eval.credit_live import TARGETS, choice, summarize
from experiment.credit_fit import FIT as PREVIOUS
from experiment.credit_fit import configure, initial, run
from experiment.preference_data import HELD
from experiment.selectivity_data import DEV, FIT, OLD, ROLES, masked, world

LIMIT = 0.02
BASE = {"cutoff": None, "narrow": 0.0}


def prepare(name):
    """Run each experience once. Reuse an identical state for every counterfactual read."""
    data, landmarks = world(name)
    support = context_support(data.perception, data.action, masked(name, data))
    params = json.loads(PREVIOUS.read_text())["selected"]
    old = name in OLD
    for npc, base in initial(data, HELD).items():
        state = init_runtime(configure(base, data, params, landmarks))
        for case in data.cases:
            start = on_contact(state, case.source)
            if set(case.probes).intersection(
                start.config.affinity_field.credit.landmarks
            ):
                raise ValueError("a probe received a landmark")
            observations = case.observations if old else (case.observation,)
            yield {
                "npc": npc,
                "case": case,
                "support": support,
                "before": [start.affinity(k) for k in case.probes],
                "initial": choice(start, case.probes if old else case.probes[::2]),
                "states": {
                    s: [run(start.config, case.source, obs, s) for obs in observations]
                    for s in TARGETS
                },
            }


def read(state, support, params):
    if params == BASE:
        return state
    field = state.config.affinity_field
    adjusted = replace(field.credit, read_filter=ReadFilter(support, **params))
    return replace(
        state,
        config=replace(state.config, affinity_field=replace(field, credit=adjusted)),
    )


def replay(prepared, params, schedule):
    rows = []
    for row in prepared:
        case = row["case"]
        probes = case.probes
        keys = probes if len(probes) == 3 else probes[::2]
        branches = []
        for rt in row["states"][schedule]:
            alt = read(rt, row["support"], params)
            branches.append(
                {
                    "after": [alt.affinity(k) for k in probes],
                    "choice": choice(alt, keys),
                }
            )
        rows.append(
            {
                "case": case.name,
                "npc": row["npc"],
                "initial": row["initial"],
                "before": row["before"],
                "branches": branches,
            }
        )
    return rows


def metrics(rows):
    results = {
        "n": len(rows),
        "choose_echo": sum(r["branches"][0]["choice"] == 1 for r in rows),
    }
    for i, role in enumerate(ROLES):
        changes = [r["before"][i] - r["branches"][0]["after"][i] for r in rows]
        results[role] = {
            "hits": sum(x >= LIMIT for x in changes),
            "mean": round(fmean(changes), 9),
        }
    return results


def preserved(current, base):
    n = base["n"]
    return {
        "far": current["far"]["hits"] <= base["far"]["hits"],
        "choice": current["choose_echo"] >= base["choose_echo"] - n * 0.02,
        **{
            role: current[role]["hits"] >= base[role]["hits"] - n * 0.05
            and current[role]["mean"] >= 0.95 * base[role]["mean"]
            for role in ("near", "ambiguous")
        },
    }


def regression(current, base):
    return (
        current["paired"] >= base["paired"] - 0.02 * base["pairs"]
        and current["directed"] >= base["directed"] - 0.02 * base["branches"]
    )


def select():
    dev = list(prepare(DEV))
    previous = [row for name in OLD for row in prepare(name)]
    trials = []
    for narrow in (0.0, 0.12, 0.25, 0.5, 1.0):
        for cutoff in (None, 0.05, 0.1, 0.15, 0.20, 0.25, 0.30):
            params = {"narrow": narrow, "cutoff": cutoff}
            family = (
                ("both" if narrow else "context")
                if cutoff is not None
                else ("narrow" if narrow else "base")
            )
            scores = {}
            valid = True
            for s in TARGETS:
                dev_scores = metrics(replay(dev, params, s))
                old = summarize(replay(previous, params, s), s)
                scores[s] = {
                    "dev": dev_scores,
                    "regression": {
                        k: old[k]
                        for k in ("paired", "pairs", "directed", "branches", "safe")
                    },
                }
                if trials:
                    ref = trials[0]["scores"][s]
                    valid &= all(
                        preserved(dev_scores, ref["dev"]).values()
                    ) and regression(old, ref["regression"])
            trials.append(
                {"family": family, "params": params, "scores": scores, "valid": valid}
            )

    def order(row):
        m = [x["dev"] for x in row["scores"].values()]
        return (
            not row["valid"],
            sum(v["echo"]["hits"] for v in m),
            sum(v["echo"]["mean"] for v in m),
            -sum(v["near"]["mean"] + v["ambiguous"]["mean"] for v in m),
        )

    best = {
        family: min((r for r in trials if r["family"] == family), key=order)
        for family in ("base", "narrow", "context", "both")
    }
    winner = min(best.values(), key=order)
    return {
        "selected": winner["family"],
        "modes": {k: v["params"] for k, v in best.items()},
        "trials": trials,
    }


if __name__ == "__main__":
    fit = select()
    FIT.write_text(
        json.dumps(fit, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(fit["selected"], fit["modes"])
