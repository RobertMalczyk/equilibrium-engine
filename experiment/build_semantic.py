"""Encode descriptions once, on CPU, from a local Sentence Transformers model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
DATA = Path(__file__).resolve().parents[1] / "data/affinity"


def compile_index(catalog, encode):
    """The encoder sees only strings. IDs, profile values and game outcomes never enter it."""
    groups = ("objects", "people", "memories", "encounters")
    if not isinstance(catalog, dict) or set(catalog) - set(groups):
        raise ValueError(f"expected a catalog with sections from {groups}")
    texts = {}
    for group in groups:
        rows = catalog.get(group, {})
        if not isinstance(rows, dict):
            raise ValueError(f"{group} must map IDs to descriptions")
        for key, text in rows.items():
            if not isinstance(key, str) or not key or key in texts:
                raise ValueError(f"invalid or duplicate ID {key}")
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{key} needs a description")
            texts[key] = text
    if not texts:
        raise ValueError("empty catalog")
    vectors = encode(list(texts.values()))
    return {
        "model": MODEL,
        "revision": REVISION,
        "dimensions": len(vectors[0]),
        "catalog": catalog,
        "vectors": {
            key: [round(float(x), 7) for x in v]
            for key, v in zip(texts, vectors, strict=True)
        },
    }


def local_encoder():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        MODEL, revision=REVISION, device="cpu", local_files_only=True
    )
    return lambda texts: model.encode(
        texts, normalize_embeddings=True, show_progress_bar=False
    )


def write_index(output: Path, catalog: dict, encode):
    data = compile_index(catalog, encode)
    # Keep one vector per line. A new build is reviewable without dumping weights to a console.
    vectors = data.pop("vectors")
    header = json.dumps(data, ensure_ascii=False, indent=2)[:-2]
    lines = [
        f"    {json.dumps(key)}: {json.dumps(v, allow_nan=False)}"
        for key, v in vectors.items()
    ]
    output.write_text(
        header + ',\n  "vectors": {\n' + ",\n".join(lines) + "\n  }\n}\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"{len(vectors)} vectors x {data['dimensions']} -> {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DATA / "world.yaml")
    parser.add_argument("--output", type=Path, default=DATA / "world.minilm.json")
    args = parser.parse_args()
    write_index(
        args.output,
        yaml.safe_load(args.catalog.read_text(encoding="utf-8")),
        local_encoder(),
    )


if __name__ == "__main__":
    main()
