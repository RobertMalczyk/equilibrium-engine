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
