"""Audit the curated diary records or rebuild their frozen perception index."""

from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from engine.semantic import load_index
from experiment.build_semantic import MODEL, REVISION, local_encoder, write_index

DATA = Path(__file__).resolve().parents[1] / "data/diaries"
INDEX = DATA / "cues.minilm.json"
PREFIX = 5


@dataclass(frozen=True)
class Record:
    day: date
    key: str
    kind: str
    sign: int

    @property
    def positive(self):
        return int(self.sign > 0)


def corpus():
    objects, diaries = {}, {}
    for path in sorted(DATA.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        entries = []
        for row in raw["entries"]:
            day = date.fromisoformat(row["date"])
            if entries and day <= entries[-1].day:
                raise ValueError(f"{path}: dates must strictly increase")
            if (
                row["kind"] not in ("appraisal", "choice")
                or type(row["sign"]) is not int
                or row["sign"] not in (-1, 1)
            ):
                raise ValueError(f"{path}: invalid observation")
            if not row["evidence"] or not row.get("source", raw["source"]).startswith(
                "https://"
            ):
                raise ValueError(f"{path}: missing evidence or reference")
            cue = row["cue"].strip()
            key = hashlib.sha256(cue.casefold().encode("utf-8")).hexdigest()[:16]
            if not cue or key in objects:
                raise ValueError(f"{path}: missing or duplicate cue")
            objects[key] = cue
            entries.append(Record(day, key, row["kind"], row["sign"]))
        if sum(r.kind == "appraisal" for r in entries) <= PREFIX:
            raise ValueError(f"{path}: no appraisal after the personalization cutoff")
        diaries[path.stem] = entries
    return diaries, {"objects": objects}


def load():
    diaries, catalog = corpus()
    index = load_index(INDEX)
    if (index.model, index.revision, index.dimensions) != (
        MODEL,
        REVISION,
        384,
    ) or index.catalog != catalog:
        raise ValueError("stale cue index, run python -m experiment.diary_data --embed")
    return diaries, index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--embed", action="store_true", help="rebuild from local MiniLM cache"
    )
    if parser.parse_args().embed:
        write_index(INDEX, corpus()[1], local_encoder())
    data, _ = load()
    for name, rows in data.items():
        print(
            name,
            len(rows),
            "records,",
            sum(r.kind == "choice" for r in rows),
            "decisions",
        )
