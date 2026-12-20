"""One pre-specified follow-up, with counts of lost decisions and preserved mistakes."""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from eval.credit_live import TARGETS, summarize
from eval.selectivity import compare, controls, effects, score
from experiment.selectivity_data import (
    DATA,
    FIT,
    FRESH,
    MATCHED,
    OLD,
    REPLICATION,
    ROLES,
)
from experiment.selectivity_fit import BASE, metrics, prepare, replay

REPORT = Path(__file__).with_name("selectivity_replication.json")
STRESS = REPORT.with_name("selectivity_matched.json")
CONTEXT = {"cutoff": 0.15, "narrow": 0.0}


def reviewers():
    labels = json.loads((DATA / "blind.json").read_text())
    counts = {role: Counter() for role in ROLES}
    for name in FRESH:
        rng = random.Random(name + "-blind-42")
        if len(labels[name]) != 20:
            raise ValueError("incomplete blind scores")
        for record in labels[name]:
            keys = list(ROLES)
            rng.shuffle(keys)
            for role, value in zip(keys, record, strict=True):
                counts[role][value] += 1
    return counts


def eligible(record):
    """Where can the check apply to the intended channel? Role only used for scoring."""
    case = record["case"]
    side = (int(case.name.split("/")[1]) - 1) % 2
    return [(k, f"{side}/{case.source}") in record["support"] for k in case.probes]


def losses(rows, base, records):
    result = {
        role: {"eligible": 0, "eligible_hits": 0, "lost": 0, "gained": 0}
        for role in ROLES
    }
    for row, ref, record in zip(rows, base, records, strict=True):
        a, b = effects(row), effects(ref)
        for i, possible in enumerate(eligible(record)):
            stats = result[ROLES[i]]
            stats["eligible"] += int(possible)
            stats["eligible_hits"] += int(possible and b[i])
            stats["lost"] += int(a[i] < b[i])
            stats["gained"] += int(a[i] > b[i])
    return result


def evaluate(groups=REPLICATION):
    fit = json.loads(FIT.read_text())
    modes = {"base": BASE, "context": CONTEXT, "both": fit["modes"]["both"]}
    old = [r for name in OLD for r in prepare(name)]
    fresh = [r for name in groups for r in prepare(name)]
    report = {}
    for s in TARGETS:
        results = {}
        for name, params in modes.items():
            rows = replay(fresh, params, s)
            past = replay(old, params, s)
            m = metrics(rows)
            regression = summarize(past, s)
            output = {
                "rows": rows,
                "metrics": m,
                "regression": regression,
                "orbit": summarize(
                    [r for r in past if r["case"].startswith("orbit/")], s
                ),
                "groups": {
                    k: metrics([r for r in rows if r["case"].startswith(k + "/")])
                    for k in groups
                },
            }
            if name != "base":
                ref = results["base"]
                changes = losses(rows, ref["rows"], fresh)
                paired = compare(rows, ref["rows"])
                output.update(
                    {
                        "paired": paired,
                        "changes": changes,
                        "passes": score(
                            m, ref["metrics"], regression, ref["regression"]
                        ),
                        "strict": not any(
                            [
                                changes["near"]["lost"],
                                changes["ambiguous"]["lost"],
                                paired["lost"],
                            ]
                        ),
                    }
                )
            results[name] = output
        report[s] = results
    return {
        "selected": "context",
        "modes": modes,
        "results": report,
        "rare_checks": controls(fresh, CONTEXT),
    }


def save(report, path):
    path.write_text(
        json.dumps(report, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for s, variants in report["results"].items():
        for mode, results in variants.items():
            print(s, mode, results["metrics"], results.get("passes"))
        print("context", variants["context"]["changes"], variants["context"]["paired"])


if __name__ == "__main__":
    print("Independent check of initial panel", reviewers())
    save(evaluate(), REPORT)
    save(evaluate(MATCHED), STRESS)
