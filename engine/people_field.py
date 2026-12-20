"""First impressions and optional learning from raw events with an identified source."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from engine import affinity_field as kernel
from engine.clamp import clamp01

if TYPE_CHECKING:
    from engine.schema import RawEvent, Relations

DIMS = ("trust", "respect", "resentment")
Values = dict[str, dict[str, float]]  # dimension -> anchor -> value


@dataclass(frozen=True)
class PeopleField:
    """One frozen geometry with independent value components per anchor."""

    geometry: kernel.AffinityField
    authored: Values
    outcomes: dict[str, dict[str, float]]
    weights: dict[str, dict[str, float]]
    prior_weight: float


def _components(raw, ctx, *, signed):
    if not isinstance(raw, dict) or set(raw).difference(DIMS):
        raise ValueError(f"{ctx}: expected components from {DIMS}")
    out = {}
    for dim, value in raw.items():
        v = kernel.finite_number(value, f"{ctx}.{dim}")
        if abs(v) > 1.0 or (not signed and v < 0.0):
            raise ValueError(f"{ctx}.{dim}: component out of range")
        out[dim] = v
    return out


def build(raw, ctx="people_field", *, dt=1.0) -> PeopleField | None:
    if not raw:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("anchors"), list):
        raise ValueError(f"{ctx}: expected a mapping with anchors")
    geometry = dict(raw)
    if "baseline" in raw:
        raise ValueError(f"{ctx}: scalar baseline is only valid for objects")
    anchors = []
    components = []
    for row in raw["anchors"]:
        if not isinstance(row, dict) or "value" in row:
            raise ValueError(f"{ctx}: expected per-dimension values for each anchor")
        components.append(_components(row.get("values"), ctx, signed=False))
        # One shared kernel, with the three component setpoints stored separately.
        anchors.append({**row, "value": 0.0})
    geometry["anchors"] = anchors
    outcomes = {}
    if raw.get("learning") is not None:
        if not isinstance(raw["learning"], dict):
            raise ValueError(f"{ctx}.learning: expected a mapping")
        learn = dict(raw["learning"])
        if "impact" in learn:
            raise ValueError(
                f"{ctx}.learning.impact is only available for affinity_field"
            )
        events = learn.pop("outcomes", {})
        if not isinstance(events, dict) or not events:
            raise ValueError(f"{ctx}.learning.outcomes: expected event mappings")
        for name, row in events.items():
            if not isinstance(name, str) or not name or not row:
                raise ValueError(f"{ctx}.learning.outcomes: invalid entry")
            outcomes[name] = _components(
                row, f"{ctx}.learning.outcomes.{name}", signed=True
            )
        geometry["learning"] = learn
    field = kernel.build(geometry, ctx, dt=dt)
    if field is None or not field.coordinates:
        raise ValueError(f"{ctx}: expected coordinates and anchors")
    authored = {
        dim: {a.name: row.get(dim, 0.0) for a, row in zip(field.anchors, components)}
        for dim in DIMS
    }
    prior_weight = kernel.finite_number(
        raw.get("prior_weight", 0.0), f"{ctx}.prior_weight"
    )
    if not 0.0 <= prior_weight <= 1.0:
        raise ValueError(f"{ctx}.prior_weight must be in [0, 1]")
    weights = {src: kernel.shares(src, field) for src in field.coordinates}
    return PeopleField(field, authored, outcomes, weights, prior_weight)


def initial_values(field: PeopleField | None, saved=None) -> Values | None:
    if field is None or field.geometry.learning is None:
        if saved is not None:
            raise ValueError("people_values require a learning field")
        return None
    if saved is None:
        return {key: row.copy() for key, row in field.authored.items()}
    if not isinstance(saved, dict) or saved.keys() != field.authored.keys():
        raise ValueError("people_values must match configured dimensions")
    result = {}
    for dim, anchors in field.authored.items():
        row = saved[dim]
        if not isinstance(row, dict) or row.keys() != anchors.keys():
            raise ValueError(f"people_values.{dim} must match configured anchors")
        values = {
            k: kernel.finite_number(row[k], f"people_values.{dim}") for k in anchors
        }
        if any(not 0 <= v <= 1 for v in values.values()):
            raise ValueError(f"people_values.{dim} must be in [0, 1]")
        result[dim] = values
    return result


def _blend(weights: dict[str, float], values: Values) -> dict[str, float]:
    if not weights:
        return {}
    return {
        dim: clamp01(math.fsum(w * row[k] for k, w in weights.items()))
        for dim, row in values.items()
    }


def impression(
    field: PeopleField | None, values: Values | None, source: str
) -> dict[str, float]:
    if field is None:
        return {}
    return _blend(field.weights.get(source, {}), values or field.authored)


@dataclass
class Step:
    seeds: Relations
    inputs: dict[str, list[kernel.Experience]]


def prepare(
    field: PeopleField,
    values: Values | None,
    relations: Relations,
    events: list[RawEvent],
) -> Step:
    """Plan first meetings and assign raw credit without changing the start-of-tick state."""
    seeds = {}
    inputs = {dim: [] for dim in DIMS}
    for event in events:
        src = event.source
        if src is None or not field.weights.get(src):
            continue
        if src not in relations and src not in seeds:
            seeds[src] = impression(field, values, src)
        if event.type in field.outcomes:
            intensity = kernel.finite_number(event.intensity, "people_field.intensity")
            if not 0 <= intensity <= 1:
                raise ValueError("people_field.intensity must be in [0, 1]")
            for dim, strength in field.outcomes[event.type].items():
                signal = intensity * strength
                if signal:
                    inputs[dim].append(
                        kernel.Experience(src, signal, field.weights[src].copy())
                    )
    return Step(seeds, inputs)


def advance(field: PeopleField, values: Values, step: Step) -> Values:
    learning = field.geometry.learning
    assert learning is not None
    return {
        dim: kernel.advance_values(
            learning, values[dim], step.inputs[dim], field.authored[dim], signed=False
        )
        for dim in DIMS
    }
