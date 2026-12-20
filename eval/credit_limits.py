"""Exploratory attribution/strength diagnostics. No changes to the frozen field."""

import json
from dataclasses import replace
from pathlib import Path

from engine.runtime import init_runtime
from eval.credit_contact import world
from eval.credit_live import TARGETS, summarize, trial
from experiment.credit_data import FOLLOWUPS
from experiment.credit_fit import FIT, configure, initial
from experiment.preference_data import HELD

REPORT = Path(__file__).with_name("credit_limits_results.json")


def variants(cfg):
    field = cfg.affinity_field
    yield "frozen", cfg
    yield "oracle", cfg
    yield (
        "zero_offset",
        replace(
            cfg,
            affinity_field=replace(field, credit=replace(field.credit, threshold=0)),
        ),
    )
    for rate in (0.45, 0.60):
        yield (
            f"rate_{rate}",
            replace(
                cfg,
                affinity_field=replace(
                    field, learning=replace(field.learning, rate=rate)
                ),
            ),
        )


def details(rows, schedule):
    stats = summarize(rows, schedule)
    bad_other = bad_far = 0
    for row in rows:
        for i, b in enumerate(row["branches"]):
            bad_other += abs(row["before"][1 - i] - b["after"][1 - i]) > 0.02
            bad_far += abs(row["before"][2] - b["after"][2]) > 0.02
    return {**stats, "other_over_limit": bad_other, "far_over_limit": bad_far}


def evaluate(name):
    data, landmarks = world(name)
    params = json.loads(FIT.read_text())["selected"]
    runs = {}
    routes = []
    for npc, base in initial(data, HELD).items():
        start = init_runtime(base)
        # Exact same advance coverage across variants. No probes in the bank.
        cfg = configure(
            base, data, params, landmarks + tuple(c.source for c in data.cases)
        )
        if npc == HELD[0]:
            credit = cfg.affinity_field.credit
            routes = [
                [
                    credit.contrast(c.source, o) > credit.threshold
                    for o in c.observations
                ]
                for c in data.cases
            ]
        for mode, variant in variants(cfg):
            rows = runs.setdefault(mode, {s: [] for s in TARGETS})
            for case in data.cases:
                for s in TARGETS:
                    rows[s].append(
                        trial(variant, start, case, case.observations, mode, s)
                    )
    counts = {
        "both_routed": sum(r == [True, False] for r in routes),
        "correct_routes": sum(int(a) + int(not b) for a, b in routes),
    }
    scores = {}
    for mode, schedules in runs.items():
        scores[mode] = {s: details(rows, s) for s, rows in schedules.items()}
    for schedule in TARGETS:
        # Exact expectation for independent fair routing on each branch. The
        # oracle already evaluated both possible updates for this same source.
        rows = runs["oracle"][schedule]
        counts[f"random_expected_pairs_{schedule}"] = (
            sum({b["choice"] for b in r["branches"]} == {0, 1} for r in rows) / 4
        )
    return {"routing": counts, "scores": scores}


if __name__ == "__main__":
    report = {}
    for name in (*FOLLOWUPS, "test"):
        result = evaluate(name)
        report[name] = result
        print(name, result["routing"])
        for mode, m in result["scores"].items():
            print(
                mode,
                [
                    (
                        x["paired"],
                        x["directed"],
                        x["other_over_limit"],
                        x["far_over_limit"],
                    )
                    for x in m.values()
                ],
            )
    REPORT.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
