"""Paired decisions after controlled experiences, evaluated through tick and consider."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from engine.offers import consider
from engine.runtime import init_runtime
from experiment.credit_data import TEST, indirect, panel
from experiment.credit_fit import FIT, configure, initial, run
from experiment.preference_data import HELD

REPORT = Path(__file__).with_name("credit_results.json")
TARGETS = {"strong": (0.50, 0.70), "frequent": (0.35, 0.60)}


def choice(rt, probes):
    other = rt.affinity(probes[1])
    offer = consider(rt, probes[0], alternative=other)
    if offer.score == other:
        return None
    return 0 if offer.accepted else 1


def trial(config, start, case, observations, mode, schedule):
    before = [start.affinity(key) for key in case.probes]
    result = {
        "case": case.name,
        "npc": config.id,
        "before": before,
        "initial": choice(start, case.probes),
        "branches": [],
    }
    for side, obs in enumerate(observations):
        if mode == "exact":
            # Perfect recall by ID. Even a maximal exact penalty cannot reach a new ID.
            rt = init_runtime(
                replace(config, affinities={**config.affinities, case.source: -1.0})
            )
        else:
            cfg = config
            if mode == "oracle":
                # Diagnostic ceiling for attribution only. Never train on this intervention.
                field = cfg.affinity_field
                rule = replace(field.credit, threshold=-2 if side == 0 else 2)
                cfg = replace(cfg, affinity_field=replace(field, credit=rule))
            rt = run(cfg, case.source, None if mode == "unobserved" else obs, schedule)
        after = [rt.affinity(key) for key in case.probes]
        result["branches"].append({"after": after, "choice": choice(rt, case.probes)})
    return result


def summarize(rows, schedule):
    hits = near = near_hits = safe = directed = correct = changes = 0
    directions = [0, 0]
    target, wrong, far = [], [], []
    for row in rows:
        branches = row["branches"]
        paired = [b["choice"] for b in branches] == [1, 0]
        hits += paired
        if abs(row["before"][0] - row["before"][1]) <= 0.05:
            near += 1
            near_hits += paired
        for side, branch in enumerate(branches):
            delta = [x - y for x, y in zip(row["before"], branch["after"], strict=True)]
            target.append(delta[side])
            wrong.append(delta[1 - side])
            far.append(abs(delta[2]))
            safe += far[-1] <= 0.02
            ok = target[-1] - wrong[-1] >= 0.02
            directed += ok
            directions[side] += ok
            correct += branch["choice"] == 1 - side
            changes += branch["choice"] == 1 - side and row["initial"] == side
    n = len(rows)
    pair_goal, direction_goal = TARGETS[schedule]
    return {
        "paired": hits,
        "pairs": n,
        "near_paired": near_hits,
        "near_pairs": near,
        "directed": directed,
        "by_view": directions,
        "safe": safe,
        "branches": 2 * n,
        "choices_correct": correct,
        "corrected_choices": changes,
        "mean_target": round(fmean(target), 8),
        "mean_other": round(fmean(wrong), 8),
        "mean_far": round(fmean(far), 8),
        "max_far": round(max(far), 8),
        "passes": {
            "paired": hits / n >= pair_goal,
            "directed": directed / (2 * n) >= direction_goal,
            "safe": safe / (2 * n) >= 0.95,
        },
    }


def controls(cfg, start, case):
    fresh = init_runtime(cfg)
    keys = (case.source, *case.probes)
    before = [start.affinity(k) for k in keys]
    if before != [fresh.affinity(k) for k in keys]:
        raise AssertionError("prior changed")
    for obs in case.observations:
        for schedule in ("quiet", "weak", "rare", "good"):
            rt = run(cfg, case.source, obs, schedule)
            changes = [
                rt.affinity(k) - prev for k, prev in zip(keys, before, strict=True)
            ]
            if schedule == "good":
                if min(changes) < -1e-12 or changes[0] <= 0:
                    raise AssertionError("bad sign")
            elif (
                max(map(abs, changes)) > 1e-12
                or rt.affinity_values != fresh.affinity_values
            ):
                raise AssertionError(f"unwanted change: {schedule}")
    return 2


def evaluate():
    data = panel(test=True)
    params = json.loads(FIT.read_text(encoding="utf-8"))["selected"]
    extra, rephrasings = indirect()
    baselines = initial(data, HELD)
    modes = (
        "exact",
        "legacy",
        "unobserved",
        "observed",
        "oracle",
        "indirect",
        "half",
        "missing",
    )
    runs = {mode: {s: [] for s in TARGETS} for mode in modes}
    checks = 0
    routes = []
    for name, base in baselines.items():
        start = init_runtime(base)
        observed = configure(base, data, params)
        field = observed.affinity_field
        indirect_field = replace(
            field, credit=replace(field.credit, observations=extra)
        )
        other = replace(observed, affinity_field=indirect_field)
        halves = [
            configure(
                base,
                data,
                params,
                tuple(c.source for c in data.cases if c.name.startswith(group + "/")),
            )
            for group in TEST
        ]
        for case, paraphrases in zip(data.cases, rephrasings, strict=True):
            checks += controls(observed, start, case)
            if name == HELD[0]:
                for side, (obs, indirect_obs) in enumerate(
                    zip(case.observations, paraphrases, strict=True)
                ):
                    routes.append(
                        {
                            "case": case.name,
                            "side": side,
                            "observed": field.credit.contrast(case.source, obs),
                            "indirect": indirect_field.credit.contrast(
                                case.source, indirect_obs
                            ),
                        }
                    )
            group = TEST.index(case.name.split("/")[0])
            configs = {
                "legacy": base,
                "exact": base,
                "indirect": other,
                "half": halves[group],
                "missing": halves[1 - group],
            }
            for mode in modes:
                observations = paraphrases if mode == "indirect" else case.observations
                for schedule in TARGETS:
                    runs[mode][schedule].append(
                        trial(
                            configs.get(mode, observed),
                            start,
                            case,
                            observations,
                            mode,
                            schedule,
                        )
                    )
    scores = {
        mode: {s: summarize(rows, s) for s, rows in schedules.items()}
        for mode, schedules in runs.items()
    }
    return {
        "params": params,
        "controls_per_schedule": checks,
        "routes_correct": {
            m: sum((r[m] > params["threshold"]) == (r["side"] == 0) for r in routes)
            for m in ("observed", "indirect")
        },
        "routes": routes,
        "scores": scores,
        "runs": runs,
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("routing", result["routes_correct"])
    print(
        "mode schedule paired near directed by_view safe mean_target mean_other mean_far"
    )
    for mode, schedules in result["scores"].items():
        for schedule, m in schedules.items():
            print(
                mode,
                schedule,
                m["paired"],
                f"{m['near_paired']}/{m['near_pairs']}",
                m["directed"],
                m["by_view"],
                m["safe"],
                m["mean_target"],
                m["mean_other"],
                m["mean_far"],
            )
