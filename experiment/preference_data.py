"""Paired AI judgments. Projection to training profiles happens before fitting."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import yaml

from engine.semantic import load_index
from experiment.build_semantic import MODEL, REVISION, local_encoder, write_index

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/preference_pairs"
PROFILES = ("lutek", "edda", "branic", "wojslaw", "cichy", "halgrim", "welf")
HELD = ("branic", "halgrim")
KNOWN = tuple(p for p in PROFILES if p not in HELD)
TRAITS = (
    "reactivity",
    "patience",
    "base_self_control",
    "need_for_control",
    "pride",
    "novelty_seeking",
    "threat_sensitivity",
    "trust_disposition",
    "gratitude",
    "stoicism",
)
SIZES = {"train": 48, "validation": 16, "test": 20}
FIT = ROOT / "experiment/preference_fit.json"
BANK = DATA / "train.minilm.json"


def cue_id(text):
    return hashlib.sha256(" ".join(text.casefold().split()).encode()).hexdigest()[:16]


def rows(split):
    raw = yaml.safe_load((DATA / f"{split}.yaml").read_text(encoding="utf-8"))
    if len(raw) != SIZES[split]:
        raise ValueError(f"{split}: unexpected pair count")
    for row in raw:
        if (
            set(row) != {"a", "b", "votes"}
            or len(row["votes"]) != len(PROFILES)
            or set(row["votes"]) - set("AB")
        ):
            raise ValueError(f"{split}: invalid votes")
        if not all(isinstance(row[k], str) and row[k].strip() for k in ("a", "b")):
            raise ValueError(f"{split}: missing text")
    return raw


def catalog(split, records):
    group = "memories" if split == "train" else "objects"
    texts = [row[k].strip() for row in records for k in ("a", "b")]
    cues = {cue_id(text): text for text in texts}
    if len(cues) != 2 * len(records):
        raise ValueError(f"{split}: duplicate cue")
    return {group: cues}


def read_split(split, names):
    if split != "test" and not set(names) <= set(KNOWN):
        raise ValueError("held-out votes are unavailable for fitting")
    records = rows(split)
    index = load_index(DATA / f"{split}.minilm.json")
    if (index.model, index.revision, index.dimensions) != (
        MODEL,
        REVISION,
        384,
    ) or index.catalog != catalog(split, records):
        raise ValueError(f"{split}: stale index")
    pairs = [(cue_id(row["a"]), cue_id(row["b"])) for row in records]
    votes = [
        [1 if row["votes"][PROFILES.index(n)] == "A" else -1 for n in names]
        for row in records
    ]
    return index, pairs, votes


def traits(name):
    raw = yaml.safe_load(
        (ROOT / "data/personas" / f"{name}.yaml").read_text(encoding="utf-8")
    )
    return {t: float(raw["traits"][t]) for t in TRAITS}


def audit(embed=False):
    catalogs = {split: catalog(split, rows(split)) for split in SIZES}
    keys = [key for c in catalogs.values() for group in c.values() for key in group]
    if len(keys) != len(set(keys)):
        raise ValueError("cue shared between partitions")
    if embed:
        encode = local_encoder()
        for split, c in catalogs.items():
            write_index(DATA / f"{split}.minilm.json", c, encode)
    for split in SIZES:
        index, pairs, _ = read_split(split, KNOWN)
        print(split, len(pairs), "pairs,", len(index.vectors), "cues")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    audit(parser.parse_args().embed)
