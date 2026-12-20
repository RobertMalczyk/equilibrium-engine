"""Compile cached or hand-rated objects to a persona YAML fragment, entirely offline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from engine import affinity_field


def _number(value, name: str, minimum: float = -1.0) -> float:
    if type(value) not in (int, float) or not minimum <= value <= 1:
        raise ValueError(f"{name} must be a number in [{minimum}, 1]")
    return float(value)


def ratings(entities: list[dict], cache: dict) -> dict[str, list[float]]:
    """Resolve the closed vocabulary in manifest order. Inline ratings take precedence."""
    if not isinstance(entities, list) or not isinstance(cache, dict):
        raise ValueError("expected an entities list and an optional name-to-axes cache")
    result = {}
    for row in entities:
        name = row.get("name") if isinstance(row, dict) else None
        if not isinstance(name, str) or not name.strip() or name in result:
            raise ValueError(f"invalid or duplicate entity name {name!r}")
        if row.get("category", "object") != "object":
            raise ValueError(f"{name}: only object ratings are supported")
        axes = row.get("axes", cache.get(name))
        if not isinstance(axes, list) or len(axes) != 4:
            raise ValueError(
                f"{name}: expected four ratings [threat, disgust, care, delight]"
            )
        result[name] = [_number(x, f"{name} axis", 0.0) for x in axes]
        if not any(result[name]) and row.get("group") != "neutral":
            raise ValueError(f"{name}: zero vector requires explicit group: neutral")
    return result


def compile_field(manifest: dict, cache: dict) -> dict:
    """Use only the declared anchors for interpolation. Other labels are for evaluation."""
    rows = manifest.get("entities")
    axes = ratings(rows, cache)
    anchors = [
        {"name": row["name"], "value": _number(row.get("valence"), row["name"])}
        for row in rows
        if row.get("group") == "anchor"
    ]
    if not anchors:
        raise ValueError("at least one entity must have group: anchor")
    pins = manifest.get("affinities", {})
    if not isinstance(pins, dict) or not pins.keys() <= axes.keys():
        raise ValueError("affinities must map manifest names to exact values")
    raw = {
        "tau": manifest.get("tau", 0.1),
        "w0": manifest.get("w0", 0.0),
        # A completely neutral rating has no direction. Leave it on the neutral fallback.
        "coordinates": {name: v for name, v in axes.items() if any(v)},
        "anchors": anchors,
    }
    if "learning" in manifest:
        raw["learning"] = manifest["learning"]
    field = affinity_field.build(raw)
    raw["baseline"] = {
        name: affinity_field.resolve(name, field) for name in raw["coordinates"]
    }
    return {
        "affinity_field": raw,
        "affinities": {name: _number(value, name) for name, value in pins.items()},
    }


def check_geometry(cache: dict) -> list[str]:
    """Keep the original labels and 22 pairs fixed even for a custom game manifest."""
    import numpy as np

    from experiment import embed_geometry

    rows = embed_geometry.load_entities()
    axes = ratings(rows, cache)
    vectors = embed_geometry._unit_rows(np.array(list(axes.values())))
    result = embed_geometry.analyze_geometry(
        "offline ratings", rows, np.clip(vectors @ vectors.T, -1.0, 1.0)
    )
    ok, checks = embed_geometry.go_nogo(result)
    if not ok:
        raise ValueError("geometry gate failed: " + ", ".join(checks))
    return checks


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--cache", type=Path, help="existing name-to-axes JSON")
    parser.add_argument(
        "--gate", action="store_true", help="check the 22-pair fixture before writing"
    )
    parser.add_argument("-o", "--output", type=Path, help="default: stdout")
    args = parser.parse_args(argv)
    try:
        if args.output and any(
            args.output.resolve() == source.resolve()
            for source in (args.manifest, args.cache)
            if source
        ):
            raise ValueError("choose a separate output file to preserve your inputs")
        manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("expected a YAML mapping")
        cache = json.loads(args.cache.read_text(encoding="utf-8")) if args.cache else {}
        fragment = compile_field(manifest, cache)
        if args.gate:
            effective = cache | ratings(manifest["entities"], cache)
            for check in check_geometry(effective):
                print(check, file=sys.stderr)
        output = yaml.safe_dump(fragment, sort_keys=False, allow_unicode=True)
        if args.output:
            args.output.write_text(output, encoding="utf-8", newline="\n")
        else:
            sys.stdout.write(output)
    except (ValueError, TypeError, OSError, yaml.YAMLError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
