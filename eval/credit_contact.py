"""Compare static, incremental and advance coverage. Also retain prior episodes."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from engine.credit import on_contact
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from eval.credit_live import TARGETS, choice, summarize, trial
from experiment.credit_data import FOLLOWUPS, load_panel
from experiment.credit_fit import FIT, SCHEDULES, configure, initial
from experiment.preference_data import HELD

REPORT = Path(__file__).with_name("credit_contact_results.json")


def world(name):
    """Old points use only unlabeled development sources. Probes never serve as landmarks."""
    old, new = load_panel("dev"), load_panel(name)
    keys = tuple(c.source for c in old.cases)

    def join(bank, index):
        texts = {k: bank.catalog["objects"][k] for k in keys}
        return replace(
            index,
            catalog={"objects": texts | index.catalog["objects"]},
            vectors={k: bank.vectors[k] for k in keys} | index.vectors,
        )

    return replace(
        new,
        perception=join(old.perception, new.perception),
        action=join(old.action, new.action),
    ), keys


def episode(rt, t, source, observation, schedule):
    """Separate mutable state for each branch. Share only immutable configuration."""
    state = deepcopy(rt, {id(rt.config): rt.config})
    impact, times = SCHEDULES[schedule]
    for step in range(times[-1] + 1):
        event = None
        if observation is not None and step in times:
            event = RawEvent(
                type="offer_result",
                t=t + step,
                item=source,
                context={
                    "affinity_experience": -1,
                    "affinity_impact": impact,
                    "affinity_observation": observation,
                },
            )
        tick(state, t + step, event)
    return state


def sequence(start, cases, schedule):
    """Each step forks from yesterday's history. Carry one alternating branch forward."""
    rt = init_runtime(start)
    t = 0
    rows = []
    for i, case in enumerate(cases):
        rt = on_contact(rt, case.source)
        quiet = episode(rt, t, case.source, None, schedule)
        outcomes = [
            episode(rt, t, case.source, obs, schedule) for obs in case.observations
        ]
        rows.append(
            {
                "case": case.name,
                "npc": start.id,
                "initial": choice(quiet, case.probes),
                "before": [quiet.affinity(k) for k in case.probes],
                "branches": [
                    {
                        "after": [s.affinity(k) for k in case.probes],
                        "choice": choice(s, case.probes),
                    }
                    for s in outcomes
                ],
            }
        )
        rt = outcomes[i % 2]
        t += SCHEDULES[schedule][1][-1] + 1
    return rows


def evaluate(name):
    data, landmarks = world(name)
    params = json.loads(FIT.read_text(encoding="utf-8"))["selected"]
    modes = ("sparse", "contact", "preloaded", "sequence")
    runs = {m: {s: [] for s in TARGETS} for m in modes}
    for base in initial(data, HELD).values():
        start = init_runtime(base)
        sparse = configure(base, data, params, landmarks)
        preloaded = configure(
            base, data, params, landmarks + tuple(c.source for c in data.cases)
        )
        for case in data.cases:
            contact = on_contact(init_runtime(sparse), case.source)
            for mode, cfg in (
                ("sparse", sparse),
                ("contact", contact.config),
                ("preloaded", preloaded),
            ):
                for schedule in TARGETS:
                    runs[mode][schedule].append(
                        trial(cfg, start, case, case.observations, mode, schedule)
                    )
        for schedule in TARGETS:
            runs["sequence"][schedule].extend(sequence(sparse, data.cases, schedule))
    scores = {
        m: {s: summarize(rows, s) for s, rows in schedules.items()}
        for m, schedules in runs.items()
    }
    return {"scores": scores, "runs": runs}


if __name__ == "__main__":
    report = {}
    for name in (*FOLLOWUPS, "test"):
        report[name] = evaluate(name)
        for mode, schedules in report[name]["scores"].items():
            for schedule, m in schedules.items():
                print(
                    name,
                    mode,
                    schedule,
                    m["paired"],
                    m["directed"],
                    m["safe"],
                    m["max_far"],
                    m["passes"],
                )
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
