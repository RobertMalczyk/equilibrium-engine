"""Replay a common history, then let each character accept or decline separately."""

import json

from engine.breadth import with_breadth
from engine.credit import on_contact
from engine.disposition import personalize, project
from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.simulation import tick
from eval.breadth import scores
from experiment.credit_fit import FIT, configure, initial
from experiment.layer_data import DATA
from experiment.layer_fit import MODEL
from experiment.layer_world import INDEX, world
from experiment.preference_data import PROFILES

OUTPUT = DATA / "play.json"
MODES = ("population", "traits", "width", "centered")
# Source number, observed outcome, impact, ticks since previous offer.
STORY = (
    (0, -1, 1, 1),
    (1, -1, 1, 1),
    (2, -1, 1, 1),
    (6, 1, 1, 1),
    (5, 1, 1, 1),
    (4, 1, 1, 1),
    (3, 1, 1, 1),
)
CHOICE = {"free": 0.0, "poor": -0.1, "worse": -0.25, "good": 0.1}
SCHEDULES = {
    "strong": ((0, -1, 1.0, 1),),
    "weak": ((0, -1, 0.2, 1),),
    "frequent": ((0, -1, 0.2, 1),) * 4,
    "rare": ((0, -1, 0.2, 10),) * 4,
    "reward": ((3, 1, 1.0, 1),),
    "rest": ((0, -1, 1.0, 1),),
    "story": STORY,
    **dict.fromkeys(CHOICE, STORY),
}


def prepare():
    rows, events, data = world()
    models = json.loads(MODEL.read_text())
    idx = load_index(INDEX)
    surfaces = [
        project(m, idx, {k: r["text"] for k, r in rows.items() if r["group"] == domain})
        for domain, m in models.items()
    ]
    unchanged = {k: r["base"] for k, r in rows.items() if r["group"] == "control"}
    # A sensitivity check: where the game uses .5 for neutral, remove the
    # raw offset between that midpoint and each survey's average response.
    balanced = [dict(m, center=[0.5] * len(m["features"])) for m in surfaces]
    params = json.loads(FIT.read_text())["selected"]
    seed = next(k for k, r in rows.items() if r["label"] == "pets")
    configs = {}
    for name, cfg in initial(data, PROFILES).items():
        base = configure(cfg, data, params, (seed,))
        tuned = personalize(base, *surfaces, unchanged=unchanged)
        configs[name] = {
            "population": personalize(base, *surfaces, unchanged=unchanged, gain=0),
            "traits": tuned,
            "width": with_breadth(tuned, scale=0.05),
            "centered": personalize(base, *balanced, unchanged=unchanged),
        }
    return rows, events, configs


def play(actors, keys, events, schedule):
    # Independent runtime per character and per branch. No reconfiguration
    # after the first tick except extending neutral points upon actual contact.
    states = {key: init_runtime(cfg) for key, cfg in actors.items()}
    t = -1
    frames = []
    option = CHOICE.get(schedule, 0.0)
    for step, (event, signal, impact, delay) in enumerate(SCHEDULES[schedule]):
        source, observation, _ = events[event]
        now = t + (delay if step else 1)
        frame = {}
        for key, state in states.items():
            for idle in range(t + 1, now):
                tick(state, idle)
            willing = consider(state, source, alternative=option).accepted
            applies = willing or schedule not in CHOICE
            outcome = None
            if applies:
                state = states[key] = on_contact(state, source)
                offer = consider(
                    state, source, alternative=option if schedule in CHOICE else -1
                )
                outcome = offer.outcome(
                    now, signal, impact=impact, observation=observation
                )
            tick(state, now, outcome)
            frame[key] = dict(willing=willing, experienced=applies)
        if schedule not in CHOICE:
            reference = next(iter(states.values()))
            for state in states.values():
                if (
                    state.affinity_values != reference.affinity_values
                    or state.affinity_pending != reference.affinity_pending
                ):
                    raise AssertionError(
                        "different learned histories under identical exposure"
                    )
        if schedule == "rest":
            for state in states.values():
                for idle in range(now + 1, now + 25):
                    tick(state, idle)
        for key, state in states.items():
            frame[key]["scores"] = scores(state, keys)
        frames.append(frame)
        t = now
    return frames


def metrics(rows, before, results):
    keys = list(rows)
    base = before["population"][PROFILES[0]]

    def compare(prior, after, option=0.0, skip=()):
        pool = [
            (name, i) for i, k in enumerate(keys) if k not in skip for name in PROFILES
        ]
        eligible = [(n, i) for n, i in pool if prior[n][i] > option]
        return dict(
            total=len(pool),
            accepting=len(eligible),
            rejected=sum(after[n][i] <= option for n, i in eligible),
            gained=sum(prior[n][i] <= option < after[n][i] for n, i in pool),
            divided=sum(
                len({after[n][i] > option for n in PROFILES}) > 1
                for i, k in enumerate(keys)
                if k not in skip
            ),
            changed_items=sum(
                any((prior[n][i] > option) != (after[n][i] > option) for n in PROFILES)
                for i, k in enumerate(keys)
                if k not in skip
            ),
        )

    assert all(v == base for v in before["population"].values())
    starts = {m: compare(before["population"], group) for m, group in before.items()}
    changes = {}
    for s, body in results.items():
        changes[s] = {}
        for m, group in body["modes"].items():
            end = {n: g["scores"] for n, g in group[-1].items()}
            changes[s][m] = dict(
                all=compare(before[m], end, body["alternative"]),
                other=compare(before[m], end, body["alternative"], body["sources"]),
                experienced=sum(x["experienced"] for f in group for x in f.values()),
            )
    return {"start": starts, "history": changes}


def run():
    rows, events, configs = prepare()
    keys = list(rows)
    before = {
        m: {n: scores(init_runtime(cfg[m]), keys) for n, cfg in configs.items()}
        for m in MODES
    }
    results = {}
    for s, steps in SCHEDULES.items():
        actors = {(n, m): c[m] for n, c in configs.items() for m in MODES}
        frames = play(actors, keys, events, s)
        results[s] = dict(
            alternative=CHOICE.get(s, 0.0),
            signs=[signal for _, signal, *_ in steps],
            sources=[events[j][0] for j, *_ in steps],
            modes={m: [{n: f[n, m] for n in PROFILES} for f in frames] for m in MODES},
        )
        print(s, flush=True)
    return dict(
        rows=rows,
        profiles=PROFILES,
        before=before,
        results=results,
        metrics=metrics(rows, before, results),
    )


if __name__ == "__main__":
    OUTPUT.write_text(
        json.dumps(run(), allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
