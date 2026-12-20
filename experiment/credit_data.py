"""Paired consequences. Encode only text, keep roles and supervision out of the index."""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import yaml

from engine.semantic import SemanticIndex, load_index
from experiment.build_semantic import MODEL, REVISION, local_encoder, write_index
from experiment.preference_data import ROOT, cue_id

DATA = ROOT / "data/credit"
TEST = ("river", "forest")
FOLLOWUPS = ("island", "orbit")
PAIRS = ("source", "object_probe", "action_probe", "far")
EVIDENCE = ("object_evidence", "action_evidence")


@dataclass(frozen=True)
class Case:
    name: str
    source: str
    probes: tuple[str, str, str]
    observations: tuple[str, str]


@dataclass(frozen=True)
class Panel:
    cases: tuple[Case, ...]
    perception: SemanticIndex
    action: SemanticIndex
    observations: SemanticIndex


def read(name):
    return yaml.safe_load((DATA / f"{name}.yaml").read_text(encoding="utf-8"))


def catalog(groups):
    cases, descriptions, pairs = [], {}, {}
    for group in groups:
        rows = read(group)
        if len(rows) != 16:
            raise ValueError(f"{group} must contain 16 scenes")
        for i, row in enumerate(rows, 1):
            if set(row) != set(PAIRS + EVIDENCE):
                raise ValueError(f"invalid keys in {group}/{i}")
            keys = []
            for role in PAIRS:
                left, right = row[role]
                key = cue_id(left + " / " + right)
                if key in pairs:
                    raise ValueError("duplicate scene description")
                pairs[key] = left, right
                keys.append(key)
            obs = tuple(cue_id(row[k]) for k in EVIDENCE)
            cases.append(Case(f"{group}/{i}", keys[0], tuple(keys[1:]), obs))
            for text in [s for k in PAIRS for s in row[k]] + [row[k] for k in EVIDENCE]:
                if (
                    not isinstance(text, str)
                    or not text.strip()
                    or cue_id(text) in descriptions
                ):
                    raise ValueError(f"empty or repeated text in {group}/{i}: {text}")
                descriptions[cue_id(text)] = text
    return tuple(cases), descriptions, pairs


def checked_index(name, descriptions, encode=None):
    path = DATA / f"{name}.minilm.json"
    if encode:
        write_index(path, {"objects": descriptions}, encode)
    index = load_index(path)
    if (index.model, index.revision, index.dimensions) != (
        MODEL,
        REVISION,
        384,
    ) or index.catalog != {"objects": descriptions}:
        raise ValueError(f"stale index for {name}")
    return index


def panel(test=False):
    return load_panel("test" if test else "dev")


def load_panel(name):
    groups = TEST if name == "test" else (name,)
    cases, descriptions, pairs = catalog(groups)
    index = checked_index(name, descriptions)

    def remap(texts):
        return SemanticIndex(
            index.model,
            index.revision,
            index.dimensions,
            {"objects": texts},
            {k: index.vectors[cue_id(text)] for k, text in texts.items()},
        )

    return Panel(
        cases,
        remap({k: v[0] for k, v in pairs.items()}),
        remap({k: v[1] for k, v in pairs.items()}),
        remap({k: descriptions[k] for case in cases for k in case.observations}),
    )


def indirect(encode=None):
    rows = read("indirect")
    pairs = [pair for name in TEST for pair in rows[name]]
    if any(len(rows[name]) != 16 for name in TEST) or any(len(p) != 2 for p in pairs):
        raise ValueError("expected two rephrasings per test scene")
    texts = {cue_id(s): s for pair in pairs for s in pair}
    if len(texts) != 64 or set(texts) & catalog(("dev", *TEST, *FOLLOWUPS))[1].keys():
        raise ValueError("duplicate indirect observation")
    return checked_index("indirect", texts, encode), [
        tuple(map(cue_id, p)) for p in pairs
    ]


def audit(embed=False, extra=False):
    _, all_texts, _ = catalog(("dev", *TEST, *FOLLOWUPS))
    print(len(all_texts), "distinct descriptions")
    encode = local_encoder() if embed else None
    for name in ("dev", "test", *FOLLOWUPS):
        groups = TEST if name == "test" else (name,)
        checked_index(name, catalog(groups)[1], encode)
    if extra:
        indirect(encode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true")
    parser.add_argument("--indirect", action="store_true")
    args = parser.parse_args()
    audit(args.embed, args.indirect)
