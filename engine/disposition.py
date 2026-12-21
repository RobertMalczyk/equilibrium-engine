"""Apply a fitted preference shift before play, with no numerical runtime dependency."""

import math
from collections.abc import Mapping

from engine.affinity_field import finite_number
from engine.clamp import clamp_signed
from engine.credit import prefill
from engine.schema import PersonaConfig
from engine.semantic import SemanticIndex


def centered(model: dict, traits: Mapping[str, float]) -> list[float]:
    """The training population's mean traits define zero deformation."""
    result = []
    for name, center in zip(model["features"], model["center"], strict=True):
        x = finite_number(traits[name], name)
        mu = finite_number(center, "population center")
        if not (0 <= x <= 1 and 0 <= mu <= 1):
            raise ValueError("traits and centers must lie in [0,1]")
        result.append(x - mu)
    return result


def deform(
    model: dict, traits: Mapping[str, float], *, gain: float = 1.0
) -> dict[str, float]:
    """Evaluate the same response surface for any NPC. No per-person parameters."""
    strength = finite_number(gain, "trait gain")
    if not 0 <= strength <= 1:
        raise ValueError("gain must lie in [0,1]")
    offsets = centered(model, traits)
    values = {}
    for key, base, row in zip(
        model["items"], model["mean"], model["slopes"], strict=True
    ):
        if key in values or abs(finite_number(base, "mean")) > 1:
            raise ValueError("expected unique items and signed population means")
        delta = math.fsum(
            d * finite_number(b, "slope") for d, b in zip(offsets, row, strict=True)
        )
        values[key] = clamp_signed(base + strength * delta)
    return values


def project(
    model: dict,
    index: SemanticIndex,
    queries: Mapping[str, str],
    *,
    temperature: float = 0.065,
) -> dict:
    """Interpolate both the starting score and the trait slopes in one domain.

    All labels in the model and all query descriptions must be embedded with
    the same encoder. Keys in queries identify the offers only after projection.
    """
    if finite_number(temperature, "temperature") <= 0:
        raise ValueError("temperature must be positive")
    bank = model["items"]
    if not bank or len(model["mean"]) != len(bank) or len(model["slopes"]) != len(bank):
        raise ValueError("invalid surface dimensions")
    columns = [model["mean"], *zip(*model["slopes"], strict=True)]
    if len(columns) != 1 + len(model["features"]):
        raise ValueError("inconsistent trait count")
    result = dict(model, items=list(queries), mean=[], slopes=[])
    for query in queries.values():
        sim = [index.similarity(query, ref) for ref in bank]
        top = max(sim)
        if top > 1 - 1e-10:
            w = [float(v > 1 - 1e-10) for v in sim]
        else:
            w = [math.exp((v - top) / temperature) for v in sim]
        norm = math.fsum(w)
        base, *row = [
            math.fsum(x * y for x, y in zip(w, col, strict=True)) / norm
            for col in columns
        ]
        result["mean"].append(base)
        result["slopes"].append(row)
    return result


def personalize(
    config: PersonaConfig,
    *surfaces: dict,
    gain: float = 1.0,
    unchanged: Mapping[str, float] | None = None,
) -> PersonaConfig:
    """Compile separate populations without pairing survey participants."""
    scores = dict(unchanged or {})
    for model in surfaces:
        values = deform(model, config.traits, gain=gain)
        if scores.keys() & values.keys():
            raise ValueError("overlapping response surfaces")
        scores.update(values)
    return prefill(config, scores)
