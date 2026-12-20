"""Inspect the two strongest retrieved memories for each side of a new scene."""

from __future__ import annotations

import argparse
import json

from engine.affinity_field import shares
from engine.preference import learned_overlay
from eval.preference_pilot import runtime
from experiment.dual_data import FIT, geometry, load_views, panel, subset
from experiment.preference_data import PROFILES, traits


def inspect(scenes):
    fitted = json.loads(FIT.read_text(encoding="utf-8"))["combined"]
    index = geometry(load_views(), "combined", fitted["weight"])
    pairs, _ = panel("fresh", ())
    if not scenes or not all(1 <= n <= len(pairs) for n in scenes):
        raise ValueError(f"expected scene in 1..{len(pairs)}")
    keys = [key for n in scenes for key in pairs[n - 1]]
    bank = subset(index, index.catalog["memories"], "memories")
    world = subset(index, keys, "objects")
    # Shares depend only on geometry. Compute them once across all profiles.
    rt = runtime(bank, world, fitted["personal"], PROFILES[0])
    values = {}
    for name in PROFILES:
        config = learned_overlay(bank, world, fitted["personal"], traits(name))
        values[name] = {
            a["name"]: a["value"] for a in config["affinity_field"]["anchors"]
        }
    output = {}
    for k in keys:
        distribution = shares(k, rt.config.affinity_field)
        top = sorted(distribution, key=distribution.get, reverse=True)[:2]
        output[k] = {
            "cue": world.catalog["objects"][k],
            "scores": {
                n: sum(w * values[n][a] for a, w in distribution.items())
                for n in PROFILES
            },
            "neighbors": [
                {
                    "text": bank.catalog["memories"][a],
                    "weight": distribution[a],
                    "values": {n: values[n][a] for n in PROFILES},
                }
                for a in top
            ],
        }
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", nargs="?", type=int, default=74)
    parser.add_argument("--profile", choices=PROFILES, default="halgrim")
    args = parser.parse_args()
    for entry in inspect([args.scene]).values():
        print(entry["cue"], round(entry["scores"][args.profile], 6))
        for match in entry["neighbors"]:
            print(
                f"  {match['weight']:.1%} {match['values'][args.profile]:+.3f}",
                match["text"],
            )
