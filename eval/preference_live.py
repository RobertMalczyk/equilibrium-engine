"""One simulated consequence after choosing a wine. No test votes used."""

from __future__ import annotations

import json

from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.simulation import tick
from eval.preference_pilot import runtime
from experiment.preference_data import FIT, HELD, VIEW_FIT, index_path


def replay(name, views=False):
    model_path = VIEW_FIT if views else FIT
    model = json.loads(model_path.read_text(encoding="utf-8"))["personal"]
    bank = load_index(index_path("train", views))
    world = load_index(index_path("test", views))
    # These are pairs 16 (an unfamiliar or a familiar wine) and 20 (how to
    # drink spiced wine). The second pair is never acted upon.
    a, b = "85bbfeb32aba2ed6", "6945ac31e6ccf993"
    c, d = "7d0f61de15709932", "4f7519ccd0153dff"
    if not {a, b, c, d} <= world.catalog["objects"].keys():
        raise ValueError("the wine cues changed")
    rt = runtime(bank, world, model, name)
    first, second = sorted((a, b), key=rt.affinity, reverse=True)
    choice = consider(rt, first, alternative=rt.affinity(second))

    def scores(state):
        return {key: state.affinity(key) for key in (a, b, c, d)}

    result = {
        "name": name,
        "offered": [a, b],
        "untried": [c, d],
        "before": scores(rt),
        "selected": first if choice.accepted else None,
    }
    for label, signal in (("bad", -1), ("good", 1), ("unknown", None)):
        branch = init_runtime(rt.config)
        event = choice.outcome(0, signal) if choice.accepted and signal else None
        tick(branch, 0, event)
        result[label] = scores(branch)
    return result


if __name__ == "__main__":
    for use_views in (False, True):
        print("Generic view" if use_views else "Original wording")
        for persona in HELD:
            result = replay(persona, use_views)
            chosen = result["selected"]
            print(
                persona,
                "selected",
                result["offered"].index(chosen) + 1 if chosen else "tie",
            )
            print("                 A       B   new A   new B")
            for label in ("before", "bad", "good", "unknown"):
                print(
                    f"{label:8s}", " ".join(f"{v:+.5f}" for v in result[label].values())
                )
