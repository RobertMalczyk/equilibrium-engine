"""affinity_field — entity valence as a cosine-blended field over an embedding space (spec section 5).

Stage 1 of the field substrate (design of record: ``Ideas/affinity_field_unification.md``, private
overlay; diagram ``docs/diagrams/affinity_field.md``): entities are coordinates in a small vector
space (FROZEN config — any embedding generation happens offline at the perception seam and is cached
to config, never in the tick), a sparse set of authored anchors carries valences, and an UNKNOWN
entity's valence is a cosine-similarity-weighted blend of the anchors — kernel regression with a
neutral prior::

    w_a        = exp((cos(x_e, x_a) - 1) / tau)        # similarity kernel, tau = temperature
    valence(e) = sum(w_a * v_a) / (sum(w_a) + w_0)     # neutral prior: far from all anchors -> ~0

The EXACT-ENTRY OVERRIDE lives at the seam (``filters.lookup``): an explicitly-authored entity
returns its table value outright and never reaches this blend — the field generalizes to entities
nobody authored individually. Optional learning uses raw outcomes and separate per-NPC values
(docs/live_affinity.md). Debuggability: ``explain`` returns the per-anchor
contributions the blend is made of (the same math, exposed).

Coordinate hygiene (validated at build): coordinates are unit-normalized here (config may be
authored unnormalized; two entities on one ray ARE the same direction, by design); a zero vector is
a hard config error (cosine undefined). ``tau``/``w0``/gains come from config — no numeric literal
beyond structural identity constants.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from engine.clamp import clamp01, clamp_signed

if TYPE_CHECKING:
    from engine.credit import Credit
    from engine.schema import RawEvent

Vector = tuple[float, ...]


@dataclass(frozen=True)
class Anchor:
    name: str
    coord: Vector  # unit-normalized at build
    value: float  # authored valence [-1, 1]


@dataclass(frozen=True)
class ImpactGate:
    threshold: float
    decay: float


@dataclass(frozen=True)
class Learning:
    decay: float
    rate: float
    outcomes: dict[str, float]
    impact: ImpactGate | None = None


@dataclass(frozen=True)
class AffinityField:
    """Frozen field config: entity coordinates + sparse anchors + kernel params."""

    coordinates: dict[str, Vector]  # entity -> unit coordinate
    anchors: tuple[Anchor, ...]
    tau: float  # kernel temperature (> 0)
    w0: float  # neutral-prior weight (>= 0)
    learning: Learning | None = None
    baseline: dict[str, float] | None = None
    kernel_weights: dict[str, tuple[float, ...]] | None = None
    credit: Credit | None = None


def finite_number(value, ctx: str) -> float:
    """Validate a field parameter, experience or saved value before any computation."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{ctx}: expected a finite number")
    return float(value)


def _normalize(name: str, raw, ctx: str) -> Vector:
    if not isinstance(raw, (tuple, list)):
        raise ValueError(f"{ctx}: expected a coordinate vector for '{name}'")
    vec = tuple(finite_number(x, f"{ctx}.{name}") for x in raw)
    norm = math.hypot(*vec)
    if not math.isfinite(norm):
        raise ValueError(f"{ctx}: coordinate '{name}' too large")
    if norm == 0.0:
        raise ValueError(
            f"{ctx}: coordinate '{name}' is a zero vector (cosine undefined)"
        )
    return tuple(x / norm for x in vec)


def build(
    raw: dict | None, ctx: str = "affinity_field", *, dt: float = 1.0
) -> AffinityField | None:
    """Parse + validate the ``affinity_field:`` config block. ``None``/empty -> no field (identity)."""
    if not raw:
        return None
    if not isinstance(raw, dict):
        raise ValueError(f"{ctx}: expected a mapping")
    coords_raw = raw.get("coordinates", {})
    anchors_raw = raw.get("anchors", [])
    if not isinstance(coords_raw, dict) or not isinstance(anchors_raw, (list, tuple)):
        raise ValueError(f"{ctx}: expected a coordinates mapping and an anchors list")
    learn = raw.get("learning")
    if learn is not None and (not coords_raw or not anchors_raw):
        raise ValueError(f"{ctx}: learning requires coordinates and anchors")
    if not coords_raw and not anchors_raw:
        return None

    tau = finite_number(raw.get("tau", 0.0), f"{ctx}.tau")
    if tau <= 0.0:
        raise ValueError(
            f"{ctx}: tau must be > 0 when the field is populated (got {tau})"
        )
    w0 = finite_number(raw.get("w0", 0.0), f"{ctx}.w0")
    if w0 < 0.0:
        raise ValueError(f"{ctx}: w0 must be >= 0 (got {w0})")

    coordinates = {str(k): _normalize(str(k), v, ctx) for k, v in coords_raw.items()}

    dims = {len(v) for v in coordinates.values()}
    anchors: list[Anchor] = []
    names = set()
    for i, a in enumerate(anchors_raw):
        if not isinstance(a, dict):
            raise ValueError(f"{ctx}.anchors[{i}]: expected a mapping")
        name = str(a.get("name", f"anchor_{i}"))
        if not name or name in names:
            raise ValueError(f"{ctx}: empty or duplicate anchor '{name}'")
        names.add(name)
        if "coord" in a:
            coord = _normalize(name, a["coord"], ctx)
        elif name in coordinates:
            coord = coordinates[name]
        else:
            raise ValueError(
                f"{ctx}: anchor '{name}' has no coord and no matching coordinates entry"
            )
        dims.add(len(coord))
        value = finite_number(a.get("value"), f"{ctx}.{name}.value")
        anchors.append(Anchor(name=name, coord=coord, value=clamp_signed(value)))
    if len(dims) > 1:
        raise ValueError(f"{ctx}: mixed coordinate dimensionalities {sorted(dims)}")
    if not anchors:
        return None  # coordinates without anchors = nothing to blend = identity

    learning = None
    if learn is not None:
        if not isinstance(learn, dict):
            raise ValueError(f"{ctx}.learning: expected half_life and rate")
        half_life = finite_number(learn.get("half_life"), f"{ctx}.learning.half_life")
        rate = finite_number(learn.get("rate"), f"{ctx}.learning.rate")
        if not 0.0 <= rate <= 1.0:
            raise ValueError(f"{ctx}.learning.rate must be in [0, 1]")
        if half_life <= 0.0 or not math.isfinite(dt) or dt <= 0.0:
            raise ValueError(f"{ctx}: half_life and dt must be positive")
        decay = 2.0 ** (-dt / half_life)
        if decay >= 1.0:
            raise ValueError(f"{ctx}: half_life too long for this dt")
        outcomes = learn.get("outcomes", {})
        if not isinstance(outcomes, dict):
            raise ValueError(
                f"{ctx}.learning.outcomes: expected event type to valence mapping"
            )
        for key, value in outcomes.items():
            if (
                not isinstance(key, str)
                or not key
                or abs(finite_number(value, f"{ctx}.learning.outcomes.{key}")) > 1.0
            ):
                raise ValueError(
                    f"{ctx}.learning.outcomes: expected event names and values in [-1, 1]"
                )
        impact = None
        if "impact" in learn:
            spec = learn["impact"]
            path = f"{ctx}.learning.impact"
            if not isinstance(spec, dict) or set(spec) != {"threshold", "half_life"}:
                raise ValueError(f"{path}: expected threshold and half_life")
            threshold = finite_number(spec["threshold"], f"{path}.threshold")
            lifetime = finite_number(spec["half_life"], f"{path}.half_life")
            if not 0 < threshold <= 1 or lifetime <= 0:
                raise ValueError(
                    f"{path}: expected threshold in (0, 1] and positive half_life"
                )
            retention = 2.0 ** (-dt / lifetime)
            if retention >= 1.0:
                raise ValueError(f"{path}: half_life too long for this dt")
            impact = ImpactGate(threshold, retention)
        learning = Learning(decay, rate, dict(outcomes), impact)

    field = AffinityField(coordinates, tuple(anchors), tau, w0, learning)
    if raw.get("precompute"):
        # A dense semantic vector can be hundreds of components long. Only the
        # scalar ratings change during play, so compute the geometry at startup.
        weights = {k: kernel(v, field) for k, v in coordinates.items()}
        field = replace(field, kernel_weights=weights)
        field = replace(field, baseline={k: resolve(k, field) for k in coordinates})
    if "baseline" in raw:
        # Reject stale generated values if someone edits the geometry or anchors.
        if not isinstance(raw["baseline"], dict):
            raise ValueError(f"{ctx}.baseline: expected a mapping")
        baseline = {}
        for key, value in raw["baseline"].items():
            valence = finite_number(value, f"{ctx}.baseline.{key}")
            if (
                abs(valence) > 1.0
                or key not in coordinates
                or not math.isclose(
                    valence, resolve(key, field), abs_tol=1e-12, rel_tol=0.0
                )
            ):
                raise ValueError(
                    f"{ctx}: stale baseline for '{key}', rebuild the field"
                )
            baseline[key] = valence
        field = replace(field, baseline=baseline)
    return field


def kernel(x: Vector, field: AffinityField) -> tuple[float, ...]:
    """Raw weights for a unit query, also used to extend a cached field."""
    weights = []
    for anchor in field.anchors:
        cos = sum(p * q for p, q in zip(x, anchor.coord))
        weights.append(math.exp((clamp_signed(cos) - 1.0) / field.tau))
    return tuple(weights)


def explain(
    entity: str, field: AffinityField, values: Mapping[str, float] | None = None
) -> list[tuple[str, float, float]]:
    """Per-anchor contributions for ``entity``: (anchor_name, kernel_weight, anchor_value).

    For ordinary kernels the blend is sum(w*v) / (sum(w) + w0). Optional
    independent effects each compete only with w0. See read_weights.
    """
    x = field.coordinates.get(entity)
    if x is None:
        return []
    if field.credit and field.credit.neighborhood is not None:
        row = field.credit.neighborhood[entity]
        return [
            (
                a.name,
                row.get(a.name, 0.0),
                a.value if values is None else values[a.name],
            )
            for a in field.anchors
        ]
    weights = (
        field.kernel_weights[entity]
        if field.kernel_weights is not None
        else kernel(x, field)
    )
    return [
        (a.name, w, a.value if values is None else values[a.name])
        for a, w in zip(field.anchors, weights)
    ]


def resolve(
    entity: str,
    field: AffinityField,
    neutral: float = 0.0,
    values: Mapping[str, float] | None = None,
) -> float:
    """Blend an UNKNOWN entity's valence from the anchors; ``neutral`` when it has no coordinate.

    Callers apply the exact-entry override BEFORE this (``filters.lookup``): an explicitly-authored
    entity never reaches the blend.
    """
    if values is None and field.baseline is not None and entity in field.baseline:
        return field.baseline[entity]
    if field.credit and field.credit.neighborhood is not None and values is not None:
        # All landmarks are on the same view. Iterate over local neighbors
        # instead of scanning the entire contact history on every read.
        credit = field.credit
        row = credit.neighborhood.get(entity)
        if row is None:
            return neutral
        delta = math.fsum(
            credit.coefficient(0, w, field.w0, entity, k, v) * v
            for k, w in row.items()
            if (v := values.get(k, 0.0))
        )
        return clamp_signed(credit.prior[entity] + delta)
    contributions = explain(entity, field, values)
    if not contributions:
        return neutral
    if field.credit and field.credit.independent:
        # A landmark with zero learned effect should not dilute another one.
        delta = math.fsum(
            field.credit.coefficient(i, w, field.w0, entity, name, v) * v
            for i, (name, w, v) in enumerate(contributions)
        )
        return clamp_signed(field.credit.prior[entity] + delta)
    total_w = sum(w for _, w, _ in contributions)
    if total_w + field.w0 == 0.0:
        return neutral
    blended = sum(w * v for _, w, v in contributions) / (total_w + field.w0)
    if field.credit is not None:
        blended += field.credit.prior[entity]
    return clamp_signed(blended)


def read_weights(
    entity: str, field: AffinityField, values: Mapping[str, float] | None = None
) -> dict[str, float]:
    """Coefficients of the pre-clamp score, separate from normalized write shares."""
    if field.credit and field.credit.independent:
        return {
            k: field.credit.coefficient(i, w, field.w0, entity, k, v)
            for i, (k, w, v) in enumerate(explain(entity, field, values))
        }
    return shares(entity, field)


def shares(entity: str, field: AffinityField) -> dict[str, float]:
    """Fractions of a query attributable to each anchor. The remainder is neutral."""
    parts = explain(entity, field)
    total = sum(w for _, w, _ in parts) + field.w0
    return {name: w / total for name, w, _ in parts} if total else {}


def initial_values(
    field: AffinityField | None, saved: dict | None = None
) -> dict[str, float] | None:
    """Create independent anchor memory, optionally restoring an unrounded save."""
    if field is None or field.learning is None:
        if saved is not None:
            raise ValueError("affinity_values require a learning field")
        return None
    values = {a.name: a.value for a in field.anchors}
    if saved is None:
        return values
    if not isinstance(saved, dict) or saved.keys() != values.keys():
        raise ValueError("affinity_values must match the configured anchors")
    for name in values:
        value = finite_number(saved[name], f"affinity_values.{name}")
        if abs(value) > 1.0:
            raise ValueError(f"affinity_values.{name} must be in [-1, 1]")
        values[name] = value
    return values


def initial_pending(
    field: AffinityField | None, saved: dict | None = None
) -> dict[str, float] | None:
    """Uncommitted signed evidence is independent of the current valuations."""
    gate = field.learning.impact if field and field.learning else None
    if gate is None:
        if saved is not None:
            raise ValueError("affinity_pending requires learning.impact")
        return None
    pending = {a.name: 0.0 for a in field.anchors}
    if saved is None:
        return pending
    if not isinstance(saved, dict) or saved.keys() != pending.keys():
        raise ValueError("affinity_pending must match the configured anchors")
    for key in pending:
        value = finite_number(saved[key], f"affinity_pending.{key}")
        if abs(value) >= gate.threshold:
            raise ValueError(
                f"affinity_pending.{key} must be below the impact threshold"
            )
        pending[key] = value
    return pending


@dataclass(frozen=True)
class Experience:
    entity: str
    signal: float
    weights: dict[str, float]  # shares after accounting for the neutral prior


def experiences(
    field: AffinityField, pins: dict[str, float], events: list[RawEvent]
) -> list[Experience]:
    """Assign credit using only geometry and explicit raw outcomes, before appraisal."""
    if field.learning is None:
        return []
    result = []
    for event in events:
        if "affinity_experience" in event.context:
            outcome = finite_number(
                event.context["affinity_experience"], "affinity_experience"
            )
        elif event.type in field.learning.outcomes:
            outcome = field.learning.outcomes[event.type]
        else:
            continue
        entity = event.context.get("object_id", event.item)
        intensity = finite_number(event.intensity, "intensity")
        if abs(outcome) > 1.0 or not 0.0 <= intensity <= 1.0:
            raise ValueError(
                "expected affinity_experience in [-1, 1] and intensity in [0, 1]"
            )
        impact = finite_number(
            event.context.get("affinity_impact", 1.0), "affinity_impact"
        )
        if not 0 <= impact <= 1:
            raise ValueError("affinity_impact must be in [0, 1]")
        signal = outcome * intensity * impact
        if not signal or entity is None:
            continue
        if not isinstance(entity, str):
            raise ValueError("affinity experience requires a string entity id")
        if entity in pins or entity not in field.coordinates:
            continue
        observation = event.context.get("affinity_observation")
        if (
            field.credit
            and field.credit.neighborhood is not None
            and entity not in field.credit.landmarks
        ):
            raise ValueError("atlas outcome requires on_contact before tick")
        if field.credit is not None and observation is not None:
            weights = field.credit.project(field, entity, observation)
        else:
            weights = shares(entity, field)
        if weights:
            result.append(Experience(entity, signal, weights))
    return result


def advance(
    field: AffinityField, values: dict[str, float], inputs: list[Experience]
) -> dict[str, float]:
    """One synchronous step. The total learned share per anchor cannot exceed rate."""
    learning = field.learning
    assert learning is not None
    if learning.impact is not None:
        raise ValueError(
            "learning.impact requires advance_impact with affinity_pending"
        )
    return advance_values(
        learning, values, inputs, {a.name: a.value for a in field.anchors}, signed=True
    )


def advance_impact(
    field: AffinityField,
    values: dict[str, float],
    pending: dict[str, float],
    inputs: list[Experience],
) -> tuple[dict[str, float], dict[str, float], dict[str, float]]:
    """One synchronous step. Return new values, pending traces and emitted pulses.

    A strong outcome goes straight to the original learning rule. Weak
    outcomes accumulate only where their semantic footprints overlap.
    No partial trace enters perception or the normalization of a strong hit.
    """
    learning = field.learning
    assert learning is not None and learning.impact is not None
    gate = learning.impact
    direct, weak = [], []
    for event in inputs:
        (direct if abs(event.signal) >= gate.threshold else weak).append(event)
    remaining = {}
    released = {}
    for key, old in pending.items():
        trace = gate.decay * old + math.fsum(x.signal * x.weights[key] for x in weak)
        if abs(trace) >= gate.threshold:
            released[key] = clamp_signed(trace)
            trace = 0.0
        remaining[key] = trace
    updated = advance_values(
        learning,
        values,
        direct,
        {a.name: a.value for a in field.anchors},
        signed=True,
        released=released,
    )
    return updated, remaining, released


def advance_values(
    learning: Learning,
    values: dict[str, float],
    inputs: list[Experience],
    authored: dict[str, float],
    *,
    signed: bool,
    released: dict[str, float] | None = None,
) -> dict[str, float]:
    """Convex memory update. Negative evidence targets -1 for objects and 0 for relations."""
    direct_mass = math.fsum(abs(x.signal) for x in inputs)
    direct_scale = learning.rate / max(1.0, direct_mass)
    updated = {}
    for key, base in authored.items():
        relaxed = base + learning.decay * (values[key] - base)
        impulses = [x.weights[key] * x.signal for x in inputs]
        scale = direct_scale
        if released and key in released:
            # The trace already includes semantic weights. A second projection
            # would spread the same evidence twice. Cap this anchor's total step.
            impulses.append(released[key])
            scale = learning.rate / max(1.0, direct_mass + abs(released[key]))
        share = scale * math.fsum(map(abs, impulses))
        target = (
            math.fsum(impulses) if signed else math.fsum(max(0.0, x) for x in impulses)
        )
        value = (1.0 - share) * relaxed + scale * target
        updated[key] = clamp_signed(value) if signed else clamp01(value)
    return updated
