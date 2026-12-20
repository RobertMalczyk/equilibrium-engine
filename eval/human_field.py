"""Reproduce the inn experiment and export the initial responses for inspection."""

import argparse
import json

from engine.credit import on_contact, prefill
from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import SemanticIndex, load_index
from engine.simulation import tick
from experiment.build_semantic import local_encoder, write_index
from experiment.credit_data import Panel
from experiment.credit_fit import FIT, configure, initial
from experiment.human_data import DATA, INDEX, stimuli
from experiment.human_fit import MODEL
from experiment.population import initial_scores
from experiment.preference_data import cue_id
from experiment.unseen import OUTPUT as UNSEEN

WORLD = DATA / "inn.minilm.json"
OUTPUT = DATA / "inn.json"
EVIDENCE = "The drink left a bitter coating on my tongue and my stomach cramped."
SPECIFIC = "The innkeeper's red wine left a bitter coating on my tongue and my stomach cramped."


def scene():
    groups, cues = stimuli()
    # Restrict the food preference bank to food and drink.
    items = list(groups["test"])
    food = items[:12] + items[15:]
    senses = [row[-1] for row in cues]
    drinks = {0, 4, 5, 6}
    views = {}
    for i, what in enumerate(food):
        action = (
            "take a sip from the cup" if i in drinks else "taste a bite from the plate"
        )
        for j, cue in enumerate(["", *senses]):
            desc = what + (". " + cue if cue else "")
            views[cue_id(desc)] = (i, j, desc, action)
    return food, senses, views


def load_world():
    food, senses, views = scene()
    index = load_index(WORLD)

    def remap(names):
        return SemanticIndex(
            index.model,
            index.revision,
            index.dimensions,
            {"objects": names},
            {key: index.vectors[value] for key, value in names.items()},
        )

    panel = Panel(
        (),
        remap({k: v[2] for k, v in views.items()}),
        remap({k: v[3] for k, v in views.items()}),
        remap({"effect": EVIDENCE, "specific": SPECIFIC}),
    )
    cfg = initial(panel, ("branic",))["branic"]
    keys = list(views)
    # A neutral seed independent of the wine source. Reuse the game's write parameters.
    cfg = configure(cfg, panel, json.loads(FIT.read_text())["selected"], (keys[-1],))
    return cfg, food, senses, views


def populate(world, known, *, project_new=False):
    cfg, food, senses, views = world
    model = json.loads(MODEL.read_text())
    kernel = json.loads(UNSEEN.read_text())["food"]["kernel"] if project_new else None
    neutral, combined = initial_scores(
        load_index(INDEX), model, "food", known, food, senses, kernel=kernel
    )
    scores = {
        k: (neutral[i] if j == 0 else combined[i, j - 1])
        for k, (i, j, *_) in views.items()
    }
    return prefill(cfg, scores)


def run():
    world = load_world()
    _, food, senses, views = world
    rows = []
    source = next(k for k, (i, j, *_) in views.items() if (i, j) == (0, 0))
    for name, hints in [
        ("average", {}),
        ("high", {"beef steak": 1}),
        ("low", {"beef steak": -1}),
    ]:
        cfg = populate(world, hints)
        record = dict(name=name)
        for obs in ("effect", "specific"):
            state = on_contact(init_runtime(cfg), source)
            record["before"] = [consider(state, k).score for k in views]
            offer = consider(state, source)
            tick(state, 0, offer.outcome(0, -1, impact=1, observation=obs))
            record[obs] = [consider(state, k).score for k in views]
        rows.append(record)
    return dict(food=food, cues=senses, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    if parser.parse_args().embed:
        texts = {
            s: s
            for _, _, desc, act in scene()[2].values()
            for s in (desc, act, EVIDENCE, SPECIFIC)
        }
        write_index(WORLD, {"objects": texts}, local_encoder())
    result = run()
    OUTPUT.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
