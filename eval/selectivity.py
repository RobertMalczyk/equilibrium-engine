"""Paired test of accidental versus plausible affinity transfer, with scene resampling."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from eval.credit_live import TARGETS, summarize
from experiment.credit_fit import run
from experiment.selectivity_data import FIT, FRESH, OLD, ROLES
from experiment.selectivity_fit import (
    LIMIT,
    metrics,
    prepare,
    preserved,
    read,
    regression,
    replay,
)

REPORT = Path(__file__).with_name("selectivity_results.json")


def effects(row):
    outcome = row["branches"][0]
    changes = [x - y for x, y in zip(row["before"], outcome["after"], strict=True)]
    return (
        [float(x >= LIMIT) for x in changes] + changes + [float(outcome["choice"] == 1)]
    )


def compare(rows, original):
    """Sample complete scenes, preserving the two profiles and both variants together."""
    groups = defaultdict(list)
    lost = gained = 0
    for new, base in zip(rows, original, strict=True):
        if (new["case"], new["npc"], new["before"]) != (
            base["case"],
            base["npc"],
            base["before"],
        ):
            raise ValueError("unmatched runs or prior drift")
        delta = np.subtract(effects(new), effects(base))
        groups[new["case"]].append(delta)
        lost += int(delta[-1] < 0)
        gained += int(delta[-1] > 0)
    values = np.array([np.mean(group, axis=0) for group in groups.values()])
    ids = np.random.default_rng(2781).integers(len(values), size=(10000, len(values)))
    interval = np.quantile(values[ids].mean(axis=1), [0.025, 0.975], axis=0)
    labels = (*ROLES, *(r + "_mean" for r in ROLES), "choose_echo")
    return {
        "gained": gained,
        "lost": lost,
        "delta_95": {
            k: [round(float(x), 7) for x in ci]
            for k, ci in zip(labels, interval.T, strict=True)
        },
    }


def controls(prepared, params):
    for row in prepared:
        case = row["case"]
        state = read(row["states"]["strong"][0], row["support"], params)
        rare = run(state.config, case.source, case.observation, "rare")
        if [rare.affinity(k) for k in case.probes] != row["before"] or any(
            rare.affinity_values.values()
        ):
            raise AssertionError("infrequent outcomes changed the field")
    return len(prepared)


def score(current, baseline, old, old_base):
    return {
        **preserved(current, baseline),
        "echo": baseline["echo"]["hits"] > 0
        and current["echo"]["hits"] <= 0.8 * baseline["echo"]["hits"],
        "regression": regression(old, old_base),
    }


def evaluate():
    fit = json.loads(FIT.read_text())
    selected = fit["selected"]
    old = [r for name in OLD for r in prepare(name)]
    fresh = [r for name in FRESH for r in prepare(name)]
    results = {}
    for s in TARGETS:
        scores = {}
        for mode, params in fit["modes"].items():
            rows = replay(fresh, params, s)
            past = replay(old, params, s)
            m = metrics(rows)
            before = summarize(past, s)
            scores[mode] = {
                "metrics": m,
                "regression": before,
                "orbit": summarize(
                    [r for r in past if r["case"].startswith("orbit/")], s
                ),
                "groups": {
                    key: metrics([r for r in rows if r["case"].startswith(key + "/")])
                    for key in FRESH
                },
                "rows": rows,
            }
            if mode != "base":
                ref = scores["base"]
                scores[mode]["paired"] = compare(rows, ref["rows"])
                scores[mode]["passes"] = score(
                    m, ref["metrics"], before, ref["regression"]
                )
        results[s] = scores
    return {
        "selected": selected,
        "rare_checks": controls(fresh, fit["modes"][selected]),
        "results": results,
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for s, modes in result["results"].items():
        for name, run_data in modes.items():
            m = run_data["metrics"]
            print(
                s,
                name,
                [(r, m[r]["hits"], round(m[r]["mean"], 4)) for r in ROLES],
                m["choose_echo"],
                run_data.get("passes"),
            )
        print(modes[result["selected"]].get("paired"))
