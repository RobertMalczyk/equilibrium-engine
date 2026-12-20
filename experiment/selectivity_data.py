"""Compile cues and omitted-word contexts independently in each experimental world."""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import yaml

from engine.selectivity import overlaps
from engine.semantic import SemanticIndex, load_index
from eval.credit_contact import world as previous_world
from experiment.build_semantic import MODEL, REVISION, local_encoder, write_index
from experiment.credit_data import FOLLOWUPS, TEST, Panel, catalog, load_panel
from experiment.preference_data import ROOT, cue_id

DATA = ROOT / "data/selectivity"
DEV = "valley"
FRESH = ("dunes", "metro", "harbor")
REPLICATION = ("rail", "reef", "glacier")
MATCHED = ("matched",)
OLD = ("test", *FOLLOWUPS)
ROLES = ("near", "ambiguous", "echo", "far")
FIT = ROOT / "experiment/selectivity_fit.json"


@dataclass(frozen=True)
class Trial:
    name: str
    source: str
    probes: tuple[str, ...]
    observation: str


def records(name):
    rows = yaml.safe_load((DATA / f"{name}.yaml").read_text(encoding="utf-8"))
    if len(rows) != 20:
        raise ValueError(f"{name}: expected 20 scenes")
    return rows


def descriptions(name):
    cases, pairs, texts = [], {}, {}
    for i, row in enumerate(records(name), 1):
        if set(row) != {"source", *ROLES, "evidence"}:
            raise ValueError(f"{name}/{i}: invalid keys")
        ids = []
        for role in ("source", *ROLES):
            pair = row[role]
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError(f"{name}/{i}: expected a pair")
            key = cue_id(" / ".join(pair))
            if key in pairs:
                raise ValueError("duplicate offer")
            pairs[key] = pair
            ids.append(key)
        for text in [row["evidence"], *(s for k in ids for s in pairs[k])]:
            if not isinstance(text, str) or not text.strip() or cue_id(text) in texts:
                raise ValueError(f"{name}/{i}: missing or repeated description: {text}")
            texts[cue_id(text)] = text
        cases.append(
            Trial(f"{name}/{i}", ids[0], tuple(ids[1:]), cue_id(row["evidence"]))
        )
    return tuple(cases), pairs, texts


def indexed(name, texts, encode=None):
    path = DATA / f"{name}.minilm.json"
    if encode:
        write_index(path, {"objects": texts}, encode)
    index = load_index(path)
    if (index.model, index.revision, index.dimensions) != (
        MODEL,
        REVISION,
        384,
    ) or index.catalog != {"objects": texts}:
        raise ValueError(f"{name}: stale index")
    return index


def world(name, encode=None):
    if name in OLD:
        return previous_world(name)
    cases, pairs, texts = descriptions(name)
    index = indexed(name, texts, encode)
    dev = load_panel("dev")
    landmarks = tuple(c.source for c in dev.cases)

    def remap(group, base=None):
        items = (
            {k: texts[k] for k in group}
            if base is None
            else {k: p[group] for k, p in pairs.items()}
        )
        vectors = {k: index.vectors[cue_id(text)] for k, text in items.items()}
        if base is not None:
            items.update({k: base.catalog["objects"][k] for k in landmarks})
            vectors.update({k: base.vectors[k] for k in landmarks})
        return SemanticIndex(
            index.model, index.revision, index.dimensions, {"objects": items}, vectors
        )

    return Panel(
        cases,
        remap(0, dev.perception),
        remap(1, dev.action),
        remap(c.observation for c in cases),
    ), landmarks


def masked(name, data, encode=None):
    texts = sorted(
        {
            text
            for view in (data.perception, data.action)
            for _, _, a, b in overlaps(view)
            for text in (a, b)
        }
    )
    return indexed(f"{name}.masked", {t: t for t in texts}, encode)


def audit(names, encode=None):
    old = catalog(("dev", *TEST, *FOLLOWUPS))[1]
    seen = set(old)
    for name in names:
        if name not in OLD:
            texts = descriptions(name)[2]
            if set(texts) & seen:
                raise ValueError(f"{name} repeats descriptions across worlds")
            seen.update(texts)
        data, landmarks = world(name, encode)
        rest = masked(name, data, encode)
        print(
            name,
            len(data.cases),
            "scenes,",
            len(landmarks),
            "seed points,",
            len(rest.vectors),
            "contexts",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    parser.add_argument(
        "--worlds", nargs="+", default=(*OLD, DEV, *FRESH, *REPLICATION, *MATCHED)
    )
    args = parser.parse_args()
    audit(args.worlds, local_encoder() if args.embed else None)
