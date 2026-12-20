"""Generate and freeze longitudinal object preference histories, independently of the model."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

import yaml

from experiment.build_semantic import local_encoder, write_index
from experiment.story_oracle import reaction

DATA = Path(__file__).resolve().parents[1] / "data/trajectories"
SEEDS = {"train": 73117, "validation": 45007, "test": 90209}
ROLES = ("source", "near", "contrast", "far")
# Each string also has a sign-inverted twin. Never split the twins, or the theme.
COMMON = {"repeat": "++++++", "reversal": "+++---", "exception": "+++-++"}
NOVEL = {"train": "++--++", "validation": "+--++-", "test": "+-+-+-"}


def key(text):
    """Opaque ID. Even a rewording requires regenerating the index."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def catalogs(scenes, challenge):
    """No roles, preferences, events or labels in the embedding pipeline."""
    result = {}
    seen = set()

    def catalog(objects, memories):
        for text in objects + memories:
            normalized = " ".join(text.lower().split())
            if normalized in seen:
                raise ValueError(f"duplicate description: {text}")
            seen.add(normalized)
        return {
            "objects": {key(s): s for s in objects},
            "memories": {key(s): s for s in memories},
        }

    for split in SEEDS:
        result[split] = catalog(
            [scene[k] for scene in scenes[split] for k in ROLES[:3]],
            [scene[k] for scene in scenes[split] for k in ("memory", "other_memory")],
        )
    result["challenge"] = catalog(
        [s for row in challenge for s in row["objects"].values()],
        [m["text"] for row in challenge for m in row["memories"]],
    )
    return result


def generate(split, scenes):
    """Six outcomes, then two silent intervals. Probe without feeding ratings back."""
    for i, scene in enumerate(scenes):
        # The control and its memory come from a different scene in the SAME split.
        distant = scenes[(i + 1) % len(scenes)]
        items = [key(scene[r]) for r in ROLES[:3]] + [key(distant["source"])]
        memories = [
            key(scene["memory"]),
            key(scene["other_memory"]),
            key(distant["memory"]),
        ]
        for temperament in ("curious", "cautious"):
            for script, signs in {**COMMON, "variation": NOVEL[split]}.items():
                family = f"{split}-{i:02}-{temperament}-{script}"
                rng = random.Random(f"{SEEDS[split]}-{family}")
                prior, other, far = [
                    round(rng.uniform(-0.55, 0.55), 3) for _ in memories
                ]
                anchors = dict(zip(memories, [prior, other, far], strict=True))
                starts = [prior, 0.8 * prior, other, far]
                ticks = [0]
                for _ in range(5):
                    ticks.append(ticks[-1] + rng.choice([1, 1, 2, 3, 5]))
                magnitudes = [rng.randint(50, 100) / 100 for _ in ticks]
                if script == "reversal":
                    # Same six signed outcomes and same clock. Only their order changes.
                    magnitudes[3:] = magnitudes[:3][::-1]
                probes = [0, *(t + 1 for t in ticks), ticks[-1] + 9, ticks[-1] + 25]
                for polarity in (1, -1):
                    history = [
                        (t, m * polarity * (1 if s == "+" else -1))
                        for t, m, s in zip(ticks, magnitudes, signs, strict=True)
                    ]
                    labels = [
                        [
                            round(
                                reaction(
                                    base,
                                    role,
                                    [(t, x) for t, x in history if t < now],
                                    now,
                                    temperament,
                                ),
                                6,
                            )
                            for role, base in zip(ROLES, starts, strict=True)
                        ]
                        for now in probes
                    ]
                    yield {
                        "id": family + ("-a" if polarity == 1 else "-b"),
                        "theme": scene["theme"],
                        "script": script,
                        "temperament": temperament,
                        "anchors": anchors,
                        "events": [[t, items[0], x] for t, x in history],
                        "items": items,
                        "ticks": probes,
                        "ratings": labels,
                    }


def write_json(path, value):
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    return tuple(
        yaml.safe_load((DATA / name).read_text(encoding="utf-8"))
        for name in ("scenes.yaml", "challenge.yaml")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--embed",
        action="store_true",
        help="rebuild frozen MiniLM indexes from local cache",
    )
    args = parser.parse_args()
    scenes, challenge = sources()
    groups = catalogs(scenes, challenge)
    if args.embed:
        encode = local_encoder()
        for part, catalog in groups.items():
            write_index(DATA / f"{part}.minilm.json", catalog, encode)
    from engine.semantic import load_index

    manifest = {"seeds": SEEDS, "roles": ROLES, "files": {}}
    for part, catalog in groups.items():
        path = DATA / f"{part}.minilm.json"
        if load_index(path).catalog != catalog:
            raise ValueError(f"stale {path.name}, run with --embed")
    for split in SEEDS:
        rows = list(generate(split, scenes[split]))
        path = DATA / f"{split}.jsonl"
        path.write_text(
            "".join(
                json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n"
                for row in rows
            ),
            encoding="utf-8",
            newline="\n",
        )
        print(f"{split}: {len(scenes[split])} themes, {len(rows)} histories")
    for name in (
        "scenes.yaml",
        "challenge.yaml",
        *(f"{s}.jsonl" for s in SEEDS),
        *(f"{s}.minilm.json" for s in groups),
    ):
        manifest["files"][name] = digest(DATA / name)
    write_json(DATA / "manifest.json", manifest)


if __name__ == "__main__":
    main()
