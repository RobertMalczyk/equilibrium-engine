"""One-view, prefilled concept field with shared sparse geometry. Standard library only."""

import json
import math
import struct
from dataclasses import dataclass, replace
from pathlib import Path

from engine.affinity_field import AffinityField, ImpactGate, Learning, finite_number
from engine.breadth import with_breadth
from engine.clamp import clamp_signed
from engine.credit import Credit
from engine.disposition import centered
from engine.schema import PersonaConfig
from engine.semantic import SemanticIndex

TAU = 0.045
MIDPOINT = 0.60


@dataclass(frozen=True)
class Atlas:
    index: SemanticIndex
    rows: dict[str, dict]
    neighbors: dict[str, dict[str, float]]
    traits: dict

    def key(self, label: str) -> str:
        for key, row in self.rows.items():
            if label == row["label"]:
                return key
        raise KeyError(label)

    def bind(
        self, config: PersonaConfig, *, gain: float = 1.0, breadth: float = 0.05
    ) -> PersonaConfig:
        """Attach before init_runtime. This field occupies the ordinary affinity slot."""
        if config.affinity_field is not None:
            raise ValueError("atlas needs a free affinity field")
        if (
            not 0 <= finite_number(gain, "gain") <= 1
            or finite_number(config.dt, "dt") <= 0
        ):
            raise ValueError("expected gain in [0,1] and positive dt")
        offsets = centered(self.traits, config.traits)
        base = {}
        for k, r in self.rows.items():
            score = r["score"]
            if "slopes" in r:
                score += gain * math.fsum(
                    a * b for a, b in zip(offsets, r["slopes"], strict=True)
                )
            base[k] = clamp_signed(score)
        w0 = math.exp((MIDPOINT - 1) / TAU)
        credit = Credit(
            prior=base,
            perception=self.index,
            action=None,
            observations=None,
            landmarks=(),
            split=0,
            threshold=0.0,
            independent=True,
            action_w0=w0,
            neighborhood=self.neighbors,
        )
        learning = Learning(
            2 ** (-config.dt / 24), 0.30, {}, ImpactGate(0.5, 2 ** (-config.dt / 12))
        )
        field = AffinityField(
            self.index.vectors, (), TAU, w0, learning, base, credit=credit
        )
        return with_breadth(replace(config, affinity_field=field), scale=breadth)


def load_atlas(directory: str | Path) -> Atlas:
    path = Path(directory)
    data = json.loads((path / "catalog.json").read_text(encoding="utf-8"))
    rows = {r["key"]: r for r in data["rows"]}
    if (
        not rows
        or len(rows) != len(data["rows"])
        or len(set(r["label"] for r in rows.values())) != len(rows)
    ):
        raise ValueError("empty or duplicate atlas rows")
    dim = data["dim"]
    packed = (path / "vectors.f16").read_bytes()
    if dim <= 0 or len(packed) != 2 * dim * len(rows):
        raise ValueError("inconsistent atlas vector size")
    cols = {k: data[k] for k in ("features", "center")}
    vectors = {}
    for (key, row), vec in zip(
        rows.items(), struct.iter_unpack(f"<{dim}e", packed), strict=True
    ):
        norm = math.hypot(*vec)
        if not 0.999 < norm < 1.001 or abs(finite_number(row["score"], key)) > 1:
            raise ValueError(f"invalid atlas row {key}")
        if "slopes" in row:
            if len(row["slopes"]) != len(cols["features"]):
                raise ValueError("invalid atlas slopes")
            for s in row["slopes"]:
                finite_number(s, key)
        vectors[key] = tuple(x / norm for x in vec)
    keys = list(rows)
    graph = {k: {k: 1.0} for k in keys}
    for i, j, cos in data["edges"]:
        if (
            not 0 <= j < i < len(keys)
            or not data["cutoff"] <= finite_number(cos, "cos") <= 1
        ):
            raise ValueError("invalid atlas neighbor")
        a, b = keys[i], keys[j]
        graph[a][b] = graph[b][a] = math.exp((cos - 1) / TAU)
    index = SemanticIndex(
        data["model"],
        data["revision"],
        dim,
        {"objects": {k: r["label"] for k, r in rows.items()}},
        vectors,
    )
    return Atlas(index, rows, graph, cols)
