"""Load a prebuilt description index and attach a persona's independent preferences."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from engine.affinity_field import Vector, finite_number


@dataclass(frozen=True)
class SemanticIndex:
    model: str
    revision: str
    dimensions: int
    catalog: dict[str, dict[str, str]]
    vectors: dict[str, Vector]

    def similarity(self, a: str, b: str) -> float:
        """Cosine of the frozen unit vectors. Ratings never participate in retrieval."""
        return sum(x * y for x, y in zip(self.vectors[a], self.vectors[b]))

    def neighbors(
        self, key: str, group: str = "objects", limit: int = 5
    ) -> list[tuple[str, float]]:
        scores = [
            (other, self.similarity(key, other))
            for other in self.catalog[group]
            if other != key
        ]
        return sorted(scores, key=lambda x: (-x[1], x[0]))[:limit]

    def overlay(self, profile: dict) -> dict:
        """Return load_persona param_overrides. All entity and memory positions come from text."""
        params = dict(profile)
        for block, entities, memories in (
            ("affinity_field", "objects", "memories"),
            ("people_field", "people", "encounters"),
        ):
            if block not in profile:
                continue
            field = dict(profile[block])
            if "coordinates" in field or "baseline" in field:
                raise ValueError(
                    f"{block}: coordinates and baseline must come from the index"
                )
            if block == "affinity_field":
                field["precompute"] = True
            field["coordinates"] = {
                key: self.vectors[key] for key in self.catalog[entities]
            }
            anchors = []
            for row in field["anchors"]:
                key = row["name"]
                if "coord" in row or key not in self.catalog[memories]:
                    raise ValueError(
                        f"{block}: expected a reference to an indexed memory, got {key}"
                    )
                anchors.append({**row, "coord": self.vectors[key]})
            field["anchors"] = anchors
            params[block] = field
        return params


def combine_views(
    perception: SemanticIndex, action: SemanticIndex, perception_weight: float
) -> SemanticIndex:
    """Concatenate two unit vectors so each cosine is the requested convex blend.

    Both inputs must describe the same keys in the same groups. The derived
    encoder identity includes the mixing coefficient to prevent loading a
    learned bank at a different weight. No ratings are involved.
    """
    w = finite_number(perception_weight, "perception_weight")
    if not 0 <= w <= 1:
        raise ValueError("perception_weight must be in [0,1]")
    if (perception.model, perception.revision, perception.dimensions) != (
        action.model,
        action.revision,
        action.dimensions,
    ):
        raise ValueError("incompatible encoders for combined views")
    if perception.catalog.keys() != action.catalog.keys() or any(
        items.keys() != action.catalog[group].keys()
        for group, items in perception.catalog.items()
    ):
        raise ValueError("perception and action keys must agree")
    if w == 0:
        return action
    if w == 1:
        return perception
    left, right = math.sqrt(w), math.sqrt(1 - w)
    return SemanticIndex(
        model=f"{perception.model}:perception+action:{w}",
        revision=perception.revision,
        dimensions=perception.dimensions * 2,
        catalog={
            group: {
                k: f"{text} / {action.catalog[group][k]}" for k, text in items.items()
            }
            for group, items in perception.catalog.items()
        },
        vectors={
            k: tuple(left * v for v in vector)
            + tuple(right * v for v in action.vectors[k])
            for k, vector in perception.vectors.items()
        },
    )


def load_index(path: str | Path) -> SemanticIndex:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    catalog = raw["catalog"]
    dim = raw["dimensions"]
    keys = [key for group in catalog.values() for key in group]
    if not keys or len(set(keys)) != len(keys) or set(keys) != raw["vectors"].keys():
        raise ValueError("the index must contain exactly one vector per description")
    vectors = {}
    for key in keys:
        vec = tuple(finite_number(x, key) for x in raw["vectors"][key])
        if len(vec) != dim or not math.isclose(math.hypot(*vec), 1.0, abs_tol=1e-5):
            raise ValueError(f"{key}: expected a unit vector of dimension {dim}")
        norm = math.hypot(*vec)
        vectors[key] = tuple(x / norm for x in vec)
    return SemanticIndex(raw["model"], raw["revision"], dim, catalog, vectors)
