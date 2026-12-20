"""Stress test: retain the field through the same twenty forced adverse events."""

import json
from dataclasses import replace
from pathlib import Path

from engine.breadth import with_breadth
from engine.credit import on_contact
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from eval.breadth import MODES, NEW, PROFILES, REPORT, profiles, scores
from eval.breadth_summary import outcomes

SEQUENCE = Path(__file__).with_suffix(".json")
RULES = ("fixed", "split")


def episode(data, shared, personal, starts, reverse, spacing):
    # Apply the rule before the first tick. Keep every character's runtime alive.
    agents = {}
    for scope in ("shared", "personal"):
        for mode in RULES:
            scale, separate = MODES[mode]
            for name in PROFILES:
                npc = personal[name]
                cfg = replace(shared, traits=npc.traits) if scope == "shared" else npc
                agents[scope, mode, name] = init_runtime(
                    with_breadth(cfg, scale=scale, separate=separate)
                )
    rows = []
    cases = list(data.cases)
    if reverse:
        cases.reverse()
    for index, case in enumerate(cases):
        now = spacing * index
        harm = RawEvent(
            type="offer_result",
            t=now,
            item=case.source,
            context={
                "affinity_impact": 1.0,
                "affinity_experience": -1,
                "affinity_observation": case.observation,
            },
        )
        for key, rt in agents.items():
            for t in range(now - spacing + 1, now) if index else ():
                tick(rt, t)
            agents[key] = on_contact(rt, case.source)
        for rt in agents.values():
            tick(rt, now, harm)
        ref = agents["shared", "fixed", PROFILES[0]]
        for rt in agents.values():
            if (rt.affinity_values, rt.affinity_pending) != (
                ref.affinity_values,
                ref.affinity_pending,
            ):
                raise AssertionError("different learned histories")
        # Freeze eligibility at the start of the episode for both rules.
        first = starts[case.name]
        row = {"case": case.name, "attributed": first["attributed"], "history": {}}
        for scope in ("shared", "personal"):
            row[scope] = first[scope]
            row["history"][scope] = {
                mode: [scores(agents[scope, mode, n], case.probes) for n in PROFILES]
                for mode in RULES
            }
            if not index:
                for mode in RULES:
                    if row["history"][scope][mode] != first["strong"][scope][mode]:
                        raise AssertionError("first exposure differs from isolated run")
        rows.append(row)
    summary = {
        scope: {m: outcomes(rows, scope, "history", m) for m in RULES}
        for scope in ("shared", "personal")
    }
    return {"summary": summary, "rows": rows}


def evaluate():
    data, shared, personal = profiles(NEW)
    starts = {r["case"]: r for r in json.loads(REPORT.read_text())["rows"]}
    results = {}
    for spacing in (1, 10):
        for reverse in (False, True):
            label = ("reverse" if reverse else "forward") + f"/{spacing}"
            print(label, flush=True)
            results[label] = episode(data, shared, personal, starts, reverse, spacing)
    return results


if __name__ == "__main__":
    SEQUENCE.write_text(
        json.dumps(evaluate(), allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
