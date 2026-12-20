"""Paired perception and action descriptions, independent of NPC traits and votes."""

from __future__ import annotations

import argparse
import json

import yaml

from engine.semantic import SemanticIndex, combine_views, load_index
from experiment.build_semantic import MODEL, REVISION, local_encoder, write_index
from experiment.preference_data import DATA as PREVIOUS
from experiment.preference_data import KNOWN, PROFILES, ROOT, SIZES, cue_id, rows

DATA = ROOT / "data/dual"
FIT = ROOT / "experiment/dual_fit.json"
DOMAINS = {
    "north": ("spring", "tools", "books", "mountains"),
    "east": ("supplies", "watch", "washing", "pottery"),
    "west": ("storm", "foraging", "parcel", "tournament"),
}
MODES = ("raw", "perception", "action", "combined")
ROLES = ("source", "both", "perception", "action", "distant")


def read_yaml(name):
    return yaml.safe_load((DATA / f"{name}.yaml").read_text(encoding="utf-8"))


def records(split):
    if split == "train":
        return [r for s in ("train", "test", "transfer") for r in rows(s)]
    if split == "validation":
        return rows(split)
    if split != "fresh":
        raise ValueError(f"unknown split {split}")
    out = []
    for group in DOMAINS:
        subset = read_yaml(group)
        if len(subset) != 32:
            raise ValueError(f"unexpected length: {group}")
        for row in subset:
            if (
                set(row) != {"a", "b", "votes"}
                or len(row["votes"]) != len(PROFILES)
                or set(row["votes"]) - set("AB")
            ):
                raise ValueError(f"{group}: invalid labels")
            if not all(isinstance(row[k], str) and row[k].strip() for k in ("a", "b")):
                raise ValueError(f"{group}: missing option")
        out.extend(subset)
    return out


def panel(split, names):
    if split != "fresh" and not set(names) <= set(KNOWN):
        raise ValueError("held-out votes prohibited in development panels")
    trials = records(split)
    pairs = [(cue_id(r["a"]), cue_id(r["b"])) for r in trials]
    votes = [
        [1 if r["votes"][PROFILES.index(n)] == "A" else -1 for n in names]
        for r in trials
    ]
    return pairs, votes


def descriptions():
    raw = {}
    for split in ("train", "validation", "fresh"):
        raw[split] = {
            cue_id(r[k]): r[k].strip() for r in records(split) for k in ("a", "b")
        }
    keys = set().union(*raw.values())
    if len(keys) != 408:
        raise ValueError("options must be unique within and across splits")
    perception = {}
    action = {}
    for split in SIZES:
        action.update(
            json.loads((PREVIOUS / f"{split}.views.json").read_text(encoding="utf-8"))
        )
    for group in DOMAINS:
        lines = (DATA / f"{group}.tsv").read_text(encoding="utf-8-sig").splitlines()
        for line in lines:
            key, phrase, *view = line.split("\t")
            if (
                key in perception
                or not phrase.strip()
                or len(view) != int(key in raw["fresh"])
            ):
                raise ValueError(f"invalid or duplicate perception: {key}")
            perception[key] = phrase.strip()
            if view:
                action[key] = view[0].strip()
    if perception.keys() != keys or action.keys() != keys or not all(action.values()):
        raise ValueError("incomplete dual views")
    catalogs = {}
    for mode, sentences in (
        ("raw", {k: v for split in raw.values() for k, v in split.items()}),
        ("perception", perception),
        ("action", action),
    ):
        catalogs[mode] = {
            "memories": {k: sentences[k] for k in raw["train"]},
            "objects": {
                k: sentences[k] for split in ("validation", "fresh") for k in raw[split]
            },
        }
    for theme, probes in read_yaml("probes").items():
        for role, (obj, act) in zip(ROLES, probes, strict=True):
            for mode, text in (("perception", obj), ("action", act)):
                catalogs[mode]["objects"][f"{theme}-{role}"] = text
    return catalogs, raw


def load_views():
    return {mode: load_index(DATA / f"{mode}.minilm.json") for mode in MODES[:-1]}


def subset(index, keys, group):
    return SemanticIndex(
        index.model,
        index.revision,
        index.dimensions,
        {group: {k: index.catalog[group][k] for k in keys}},
        {k: index.vectors[k] for k in keys},
    )


def geometry(indexes, mode, weight=None):
    if mode == "combined":
        return combine_views(indexes["perception"], indexes["action"], weight)
    index = indexes[mode]
    # The source encoder is the same. Keep its three uses distinct at load time.
    return SemanticIndex(
        f"{index.model}:{mode}",
        index.revision,
        index.dimensions,
        index.catalog,
        index.vectors,
    )


def field_panel(index, split, names):
    pairs, votes = panel(split, names)
    keys = [key for pair in pairs for key in pair]
    return (
        subset(index, keys, "memories" if split == "train" else "objects"),
        pairs,
        votes,
    )


def audit(embed=False):
    catalogs, raw = descriptions()
    if embed:
        encode = local_encoder()
        for mode, cat in catalogs.items():
            write_index(DATA / f"{mode}.minilm.json", cat, encode)
    for mode, index in load_views().items():
        if (index.model, index.revision, index.dimensions) != (
            MODEL,
            REVISION,
            384,
        ) or index.catalog != catalogs[mode]:
            raise ValueError(f"stale {mode} descriptions")
        dev = {cue_id(s) for s in index.catalog["memories"].values()}
        for split in ("validation", "fresh"):
            print(
                mode,
                split,
                "exact text repeats from training",
                sum(cue_id(index.catalog["objects"][k]) in dev for k in raw[split]),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    audit(parser.parse_args().embed)
