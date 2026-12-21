"""Compile domain-local initial surfaces on a shared, pre-indexed world."""

import argparse
import json

from engine.semantic import SemanticIndex, load_index
from eval.human_field import OUTPUT as INN
from experiment.build_semantic import local_encoder, write_index
from experiment.credit_data import Panel
from experiment.layer_data import DATA, INTERESTS, MENU
from experiment.preference_data import cue_id

INDEX = DATA / "tavern.minilm.json"


def catalog():
    source = json.loads((DATA / "tavern.json").read_text(encoding="utf-8"))
    ordinary = json.loads(INN.read_text())
    rows = []
    for group, names in (("interests", INTERESTS), ("menu", MENU)):
        for name in names:
            action = (
                "spend the evening on " + name
                if group == "interests"
                else "taste a portion at the table"
            )
            rows.append(
                dict(group=group, label=name, text=name, action=action, index=None)
            )
        for i, (label, text, action) in enumerate(source[group]):
            rows.append(
                dict(group=group, label=label, text=text, action=action, index=i)
            )
    for i, (label, item, cue, action) in enumerate(source["control"]):
        text = ordinary["food"][item]
        if cue:
            text += ". " + ordinary["cues"][cue - 1]
        rows.append(
            dict(
                group="control",
                label=label,
                text=text,
                action=action,
                index=i,
                base=ordinary["rows"][0]["before"][item * 11 + cue],
            )
        )
    keys = [cue_id(r["text"] + " / " + r["action"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate offer")
    events = []
    for group, n, text in source["events"]:
        j = next(
            i for i, r in enumerate(rows) if r["group"] == group and r["index"] == n
        )
        events.append((keys[j], cue_id(text), text))
    return dict(zip(keys, rows, strict=True)), events


def world():
    idx = load_index(INDEX)
    rows, events = catalog()

    def view(names):
        return SemanticIndex(
            idx.model,
            idx.revision,
            idx.dimensions,
            {"objects": names},
            {key: idx.vectors[value] for key, value in names.items()},
        )

    return (
        rows,
        events,
        Panel(
            (),
            view({k: r["text"] for k, r in rows.items()}),
            view({k: r["action"] for k, r in rows.items()}),
            view({key: text for _, key, text in events}),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    if parser.parse_args().embed:
        rows, events = catalog()
        texts = [s for r in rows.values() for s in (r["text"], r["action"])]
        texts.extend(e[-1] for e in events)
        write_index(INDEX, {"objects": {s: s for s in texts}}, local_encoder())
    print(len(world()[0]), "offers")
