"""Paired AI judgments. Projection to training profiles happens before fitting."""

from __future__ import annotations

import argparse
import hashlib
import json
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
SIZES = {"train": 48, "validation": 16, "test": 20, "transfer": 24}
FIT = ROOT / "experiment/preference_fit.json"
VIEW_FIT = FIT.with_name("preference_views_fit.json")


def index_path(split, views):
    suffix = ".views" if views else ""
    return DATA / f"{split}{suffix}.minilm.json"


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


def catalog(split, records, views=False):
    group = "memories" if split == "train" else "objects"
    texts = [row[k].strip() for row in records for k in ("a", "b")]
    cues = {cue_id(text): text for text in texts}
    if len(cues) != 2 * len(records):
        raise ValueError(f"{split}: duplicate cue")
    if views:
        rewrite = json.loads((DATA / f"{split}.views.json").read_text(encoding="utf-8"))
        if rewrite.keys() != cues.keys() or not all(
            isinstance(s, str) and s.strip() for s in rewrite.values()
        ):
            raise ValueError(f"{split}: incomplete or stale rewrites")
        # Keep the world's object IDs. Give different memory banks distinct IDs,
        # so a fitted model cannot silently use the other geometry.
        cues = {("v-" + k if split == "train" else k): rewrite[k] for k in cues}
    return {group: cues}


def read_split(split, names, views=False):
    if split in ("train", "validation") and not set(names) <= set(KNOWN):
        raise ValueError("held-out votes are unavailable for fitting")
    records = rows(split)
    index = load_index(index_path(split, views))
    expected = catalog(split, records, views)
    if (index.model, index.revision, index.dimensions) != (
        MODEL,
        REVISION,
        384,
    ) or index.catalog != expected:
        raise ValueError(f"{split}: stale index")
    ordered = list(next(iter(expected.values())))
    pairs = list(zip(ordered[::2], ordered[1::2], strict=True))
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


def audit(embed=False, views=False):
    catalogs = {split: catalog(split, rows(split), views) for split in SIZES}
    keys = [key for c in catalogs.values() for group in c.values() for key in group]
    if len(keys) != len(set(keys)):
        raise ValueError("cue shared between partitions")
    seen = set()
    for c in catalogs.values():
        ids = {cue_id(text) for group in c.values() for text in group.values()}
        if seen & ids:
            raise ValueError("same description in multiple partitions")
        seen.update(ids)
    if embed:
        encode = local_encoder()
        for split, c in catalogs.items():
            write_index(index_path(split, views), c, encode)
    for split in SIZES:
        index, pairs, _ = read_split(split, KNOWN, views)
        print(split, len(pairs), "pairs,", len(index.vectors), "cues")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    parser.add_argument("--views", action="store_true")
    args = parser.parse_args()
    audit(args.embed, args.views)
