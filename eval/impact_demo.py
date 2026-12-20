"""One impulse or many small experiences, using the trained dual field offline."""

from __future__ import annotations

import argparse
import json
from functools import lru_cache

import yaml

from engine.affinity_field import shares
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from eval.preference_pilot import runtime
from experiment.dual_data import FIT, ROLES, geometry, load_views, subset
from experiment.preference_data import HELD, ROOT

DEMO = ROOT / "build/Impact.html"
KEYS = tuple(f"cellar-{role}" for role in ROLES)


@lru_cache(maxsize=2)
def config(name="branic"):
    fit = json.loads(FIT.read_text(encoding="utf-8"))["combined"]
    index = geometry(load_views(), "combined", fit["weight"])
    bank = subset(index, index.catalog["memories"], "memories")
    world = subset(index, KEYS, "objects")
    extra = yaml.safe_load(
        (ROOT / "data/affinity/impact.yaml").read_text(encoding="utf-8")
    )
    model = fit["personal"]
    model["learning"].update(extra)
    return runtime(bank, world, model, name).config


def replay(name="branic", impact=0.2, gap=1, count=4, outcome=-1):
    """Fixed exposures to isolate the effect of frequency and magnitude on memory."""
    if (
        name not in HELD
        or not 1 <= count <= 100
        or not 1 <= gap <= 100
        or outcome not in (-1, 1)
    ):
        raise ValueError(
            "use a held persona, 1..100 exposures, 1..100 tick intervals and a signed outcome"
        )
    cfg = config(name)
    rt = init_runtime(cfg)
    weights = shares(KEYS[0], cfg.affinity_field)
    dominant = max(weights, key=weights.get)
    rows = []
    for t in range((count - 1) * gap + 1):
        event = None
        if t % gap == 0:
            event = RawEvent(
                "tasting_result",
                t,
                item=KEYS[0],
                context={"affinity_experience": outcome, "affinity_impact": impact},
            )
        trace = tick(rt, t, event)
        if event is not None:
            gate, released = trace.affinity_impact
            direct = any(
                abs(x.signal) >= gate.threshold for x in trace.affinity_experiences
            )
            rows.append(
                {
                    "t": t,
                    "pending": rt.affinity_pending[dominant],
                    "pulse": released.get(dominant, 0.0),
                    "released": len(released),
                    "direct": direct,
                    "scores": [rt.affinity(k) for k in KEYS],
                }
            )
    fresh = init_runtime(cfg)
    return {
        "start": [fresh.affinity(k) for k in KEYS],
        "dt": cfg.dt,
        "anchor": dominant,
        "weight": weights[dominant],
        "threshold": gate.threshold,
        "decay": gate.decay,
        "events": rows,
    }


def report():
    for impact, gap, count in (
        (0.8, 1, 1),
        (0.2, 1, 1),
        (0.2, 1, 4),
        (0.2, 10, 4),
        (0.1, 1, 12),
    ):
        result = replay(impact=impact, gap=gap, count=count)
        print(f"{count} x {impact}, interval {gap} ticks")
        print(
            "  s    pending    pulse      wine    similar    object    action   distant"
        )
        for r in result["events"]:
            pulse = "direct" if r["direct"] else f"{r['pulse']:+.4f}"
            print(
                f"{r['t'] * result['dt']:3.0f}   {r['pending']:+.4f}  {pulse:>7}",
                *(f"{v:+.5f}" for v in r["scores"]),
            )


def render():
    """Package actual tick replays, with no simulation logic in the browser."""
    from pathlib import Path

    series = {}
    for name in HELD:
        for sign in (-1, 1):
            for level in range(11):
                for gap in (1, 2, 4, 10):
                    trial = replay(name, level / 10, gap, 12, sign)
                    series[f"{name}/{sign}/{level}/{gap}"] = [
                        [
                            round(r["pending"], 7),
                            round(r["pulse"], 7),
                            r["released"],
                            r["direct"],
                            *[round(v, 7) for v in r["scores"]],
                        ]
                        for r in trial["events"]
                    ]
    payload = {"series": series, "initial": {n: replay(n, count=1) for n in HELD}}
    template = Path(__file__).with_name("impact.html").read_text(encoding="utf-8")
    DEMO.parent.mkdir(exist_ok=True)
    DEMO.write_text(
        template.replace(
            "__REPLAYS__", json.dumps(payload, separators=(",", ":"), allow_nan=False)
        ),
        encoding="utf-8",
    )
    print(DEMO)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--html", action="store_true", help="build a standalone Polish replay viewer"
    )
    if parser.parse_args().html:
        render()
    else:
        report()
