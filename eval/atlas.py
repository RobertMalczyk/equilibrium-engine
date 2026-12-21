"""Measure real runtime exposure and export the local atlas explorer."""

import json
from collections import Counter
from statistics import median
from time import perf_counter

from engine.atlas import TAU, load_atlas
from engine.credit import on_contact
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona
from experiment.atlas_words import DATA, ROOT
from experiment.preference_data import PROFILES


def actor(a, name):
    return init_runtime(
        a.bind(
            load_persona(
                ROOT / "data/personas" / f"{name}.yaml",
                ROOT / "calibration/defaults.yaml",
            )
        )
    )


def experience(key, t=0, signal=-1.0, impact=1.0):
    return RawEvent(
        t=t,
        type="offer_result",
        item=key,
        context={"affinity_experience": signal, "affinity_impact": impact},
    )


def replay(rt, key, signal=-1.0, impact=1.0, times=(0,)):
    trial = on_contact(rt, key)
    for t in range(times[-1] + 1):
        tick(trial, t, experience(key, t, signal, impact) if t in times else None)
    return trial


def measure(a, rt):
    keys = list(a.rows)
    graph = a.neighbors
    print(
        Counter(r["group"] for r in a.rows.values()),
        sum("slopes" in r for r in a.rows.values()),
        "projected trait rows",
    )
    print(
        "isolated",
        sum(len(ns) == 1 for ns in graph.values()),
        "median neighbors",
        median(len(ns) - 1 for ns in graph.values()),
    )
    for u, v in [
        ("wine", "red wine"),
        ("tavern", "pub"),
        ("dance", "dancer"),
        ("thief", "robber"),
        ("scar", "scarf"),
        ("mask", "veil"),
        ("cloak", "cloakroom"),
    ]:
        k, y = a.key(u), a.key(v)
        trial = replay(rt, k)
        print(
            u,
            v,
            *[
                round(x, 4)
                for x in (
                    rt.affinity(k),
                    trial.affinity(k),
                    rt.affinity(y),
                    trial.affinity(y),
                )
            ],
        )
    for n in (0, 10, 100, 500):
        t0 = perf_counter()
        state = on_contact(rt, *keys[::7][:n])
        setup = perf_counter() - t0
        t0 = perf_counter()
        for k in keys[:1000]:
            state.affinity(k)
        elapsed = perf_counter() - t0
        t0 = perf_counter()
        for t in range(100):
            tick(state, t, experience(keys[0], t) if n else None)
        print(
            n,
            "anchors / batch ms, read us, tick ms",
            round(1000 * setup, 2),
            round(elapsed * 1000, 2),
            round((perf_counter() - t0) * 10, 3),
        )


def export(a, actors):
    keys = list(a.rows)
    learn = actors["edda"].config.affinity_field.learning
    payload = dict(
        rows=list(a.rows.values()),
        edges=json.loads((DATA / "catalog.json").read_text())["edges"],
        tau=TAU,
        rate=learn.rate,
        decay=learn.impact.decay,
        gate=learn.impact.threshold,
        people={},
    )
    for name, rt in actors.items():
        field = rt.config.affinity_field
        payload["people"][name] = dict(
            scores=[round(rt.affinity(k), 7) for k in keys],
            w0=field.w0,
            neg=(field.credit.negative_w0 or [field.w0])[0],
        )
    html = (ROOT / "eval/atlas_view.html").read_text(encoding="utf-8")
    html = html.replace("__LICENSE__", (DATA / "WordNet-LICENSE.txt").read_text())
    page = html.replace(
        "__DATA__", json.dumps(payload, separators=(",", ":")).replace("<", "\\u003c")
    )
    out = ROOT / "build/Atlas-pola.html"
    out.parent.mkdir(exist_ok=True)
    (out.parent / "WordNet-LICENSE.txt").write_bytes(
        (DATA / "WordNet-LICENSE.txt").read_bytes()
    )
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    start = perf_counter()
    a = load_atlas(DATA)
    print("load ms", round(1000 * (perf_counter() - start), 2))
    start = perf_counter()
    actors = {name: actor(a, name) for name in PROFILES}
    print("seven personas ms", round(1000 * (perf_counter() - start), 2))
    measure(a, actors["edda"])
    export(a, actors)
