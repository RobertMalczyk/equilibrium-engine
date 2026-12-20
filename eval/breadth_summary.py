"""Count errors only when the NPC would initially have taken that offer."""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

from eval.breadth import MODES, NEW, PROFILES, REPORT, SCHEDULES
from experiment.selectivity_data import ROLES

SUMMARY = Path(__file__).with_name("breadth_summary.json")


def outcomes(rows, scope, schedule, mode):
    counts = {
        role: {
            "eligible": 0,
            "errors": 0,
            "added": 0,
            "avoided": 0,
            "disagreements": 0,
            "changed_scenes": 0,
        }
        for role in ROLES
    }
    people = {name: {role: [0, 0] for role in ROLES} for name in PROFILES}
    opposites = []
    differences = []
    eligible_scenes = set()
    changed_scenes = set()
    both_eligible = 0
    directions = {
        p: {(0, 1): [], (1, 0): []} for p in combinations(range(len(PROFILES)), 2)
    }
    for row in rows:
        prior = row[scope]
        after = row[schedule][scope][mode]
        reference = row[schedule][scope]["fixed"]
        # Compare only decisions that share an initial willingness to accept.
        both = [j for j, p in enumerate(prior) if p[0] > 0 and p[1] > 0]
        both_eligible += len(both) >= 2
        misses = [PROFILES[j] for j in both if after[j][0] > 0 and after[j][1] > 0]
        alarms = [PROFILES[j] for j in both if after[j][0] <= 0 and after[j][1] <= 0]
        if misses and alarms:
            opposites.append([row["case"], misses, alarms])
        for i, role in enumerate(ROLES):
            c = counts[role]
            pool = [j for j, p in enumerate(prior) if p[i] > 0]
            accepted = [j for j in pool if after[j][i] > 0]
            rejected = [j for j in pool if after[j][i] <= 0]
            c["eligible"] += len(pool)
            if accepted and rejected:
                c["disagreements"] += 1
                if i < 2:
                    differences.append([row["case"], role])
                    for j, k in combinations(pool, 2):
                        if (j in accepted) != (k in accepted):
                            directions[j, k][
                                int(j in accepted), int(k in accepted)
                            ].append([row["case"], role, row["attributed"]])
            changed = any((after[j][i] > 0) != (reference[j][i] > 0) for j in pool)
            c["changed_scenes"] += changed
            if i < 2:
                if len(pool) >= 2:
                    eligible_scenes.add(row["case"])
                if changed:
                    changed_scenes.add(row["case"])
            for j in pool:
                error = (after[j][i] > 0) == (i == 0)
                original = (reference[j][i] > 0) == (i == 0)
                c["errors"] += error
                c["added"] += error and not original
                c["avoided"] += original and not error
                person = people[PROFILES[j]][role]
                person[0] += error
                person[1] += 1
    for v in counts.values():
        v["rate"] = round(v["errors"] / v["eligible"], 6) if v["eligible"] else None
    crossings = {}
    for (j, k), cases in directions.items():
        a, b = cases[0, 1], cases[1, 0]
        example = next(([x, y] for x in a for y in b if x[2] != y[2]), None)
        if example:
            crossings[PROFILES[j] + "/" + PROFILES[k]] = example
    return {
        "counts": counts,
        "people": people,
        "opposites": opposites,
        "crossings": crossings,
        "disagreements": differences,
        "distinct_scenes": len({k for k, _ in differences}),
        "eligible_scenes": len(eligible_scenes),
        "both_eligible": both_eligible,
        "changed_scenes": len(changed_scenes),
    }


def diagnostics(rows, schedule):
    """Exploratory checks on matched priors, independent of the primary criteria."""
    sweep = {}
    for threshold in (-0.05, -0.025, 0, 0.025, 0.05):
        eligible = both = divided = opposite = clear = 0
        for r in rows:
            prior = r["shared"][0][:2]
            after = [a[:2] for a in r[schedule]["shared"]["split"]]
            eligible += max(prior) > threshold
            both += min(prior) > threshold
            spans = [
                (min(col), max(col))
                for p, col in zip(prior, zip(*after, strict=True), strict=True)
                if p > threshold
            ]
            divided += any(lo <= threshold < hi for lo, hi in spans)
            clear += any(
                lo < threshold - 0.01 and hi > threshold + 0.01 for lo, hi in spans
            )
            declines_both = any(max(pair) <= threshold for pair in after)
            takes_both = any(min(pair) > threshold for pair in after)
            opposite += min(prior) > threshold and declines_both and takes_both
        sweep[str(threshold)] = {
            "eligible_scenes": eligible,
            "both_eligible": both,
            "divided": divided,
            "margin_over_0.01": clear,
            "opposite": opposite,
        }

    # Count all probes with a nontrivial drop, regardless of starting preference.
    reach = {}
    for side, label in enumerate(("thing", "action")):
        group = [r for r in rows if r["attributed"] == side]
        reach[label] = {"scenes": len(group)}
        for mode in ("fixed", "split"):
            reach[label][mode] = {
                npc: {
                    role: sum(
                        r["shared"][j][i] - r[schedule]["shared"][mode][j][i] >= 0.05
                        for r in group
                    )
                    for i, role in enumerate(ROLES)
                }
                for j, npc in enumerate(PROFILES)
            }
    return {"alternative": sweep, "drop_at_least_0.05": reach}


def summary(rows):
    results = {}
    for name, panel in (
        ("earlier", [r for r in rows if not r["case"].startswith(NEW + "/")]),
        ("new", [r for r in rows if r["case"].startswith(NEW + "/")]),
        ("all", rows),
    ):
        scopes = {}
        for scope in ("shared", "personal"):
            scopes[scope] = {}
            for schedule in SCHEDULES:
                stats = {m: outcomes(panel, scope, schedule, m) for m in MODES}
                limits = {}
                for role, tolerance in (("near", 0.05), ("echo", 0.02), ("far", 0.02)):
                    now, base = (stats[m]["counts"][role] for m in ("split", "fixed"))
                    limits[role] = (
                        (now["errors"] - base["errors"] <= now["eligible"] * tolerance)
                        if now["eligible"]
                        else None
                    )
                scopes[scope][schedule] = {"modes": stats, "within_limits": limits}
                if scope == "shared":
                    scopes[scope][schedule]["diagnostics"] = diagnostics(
                        panel, schedule
                    )
        results[name] = scopes
    return results


if __name__ == "__main__":
    result = summary(json.loads(REPORT.read_text())["rows"])
    SUMMARY.write_text(
        json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for group in ("all", "new"):
        for scope, experiments in result[group].items():
            for s, panel in experiments.items():
                print(group, scope, s, panel["within_limits"])
                for mode in ("fixed", "threat", "split", "double"):
                    m = panel["modes"][mode]
                    print(
                        mode,
                        [
                            (x["errors"], x["eligible"], x["disagreements"])
                            for x in m["counts"].values()
                        ],
                        "opposite",
                        len(m["opposites"]),
                        "cross",
                        len(m["crossings"]),
                    )
