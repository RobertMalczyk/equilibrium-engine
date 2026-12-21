"""Opt-in attribution from an observed consequence. No encoder or labels in tick."""

from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from engine.affinity_field import (
    AffinityField,
    Anchor,
    build,
    explain,
    finite_number,
    kernel,
    resolve,
)
from engine.selectivity import ReadFilter
from engine.semantic import SemanticIndex, combine_views

if TYPE_CHECKING:
    from engine.schema import PersonaConfig, PersonaRuntime


@dataclass(frozen=True)
class Credit:
    prior: dict[str, float]
    perception: SemanticIndex
    action: SemanticIndex | None
    observations: SemanticIndex | None
    landmarks: tuple[str, ...]
    split: int
    threshold: float
    independent: bool
    action_w0: float
    read_filter: ReadFilter | None = None
    negative_w0: tuple[float, float] | None = None
    # One perceived concept per contact in the large atlas. Pruned symmetric
    # kernel rows are shared between NPCs, including those with no contacts.
    neighborhood: dict[str, dict[str, float]] | None = None

    def coefficient(
        self, i: int, weight: float, w0: float, query: str, anchor: str, value: float
    ) -> float:
        """One neutral reference per view. Independent effects add before clipping."""
        physical = i < self.split
        neutral = w0 if physical else self.action_w0
        if value < 0 and self.negative_w0 is not None:
            neutral = self.negative_w0[0 if physical else 1]
        coefficient = weight / (weight + neutral)
        if self.read_filter is not None:
            return self.read_filter.apply(query, anchor, coefficient)
        return coefficient

    def contrast(self, item: str, observation: str) -> float:
        """Positive when the observation is closer to the thing than the act."""
        if self.observations is None or self.action is None:
            raise ValueError(
                "a single-view atlas takes outcomes without affinity_observation"
            )
        if (
            not isinstance(observation, str)
            or observation not in self.observations.vectors
        ):
            raise ValueError("unindexed affinity_observation")
        vector = self.observations.vectors[observation]
        return math.fsum(
            v * (p - a)
            for v, p, a in zip(
                vector,
                self.perception.vectors[item],
                self.action.vectors[item],
                strict=True,
            )
        )

    def project(
        self, field: AffinityField, item: str, observation: str
    ) -> dict[str, float]:
        """Mask one view before normalizing. Keep neutral mass even in a sparse region."""
        physical = self.contrast(item, observation) > self.threshold
        weights = {
            name: weight if (i < self.split) == physical else 0.0
            for i, (name, weight, _) in enumerate(explain(item, field))
        }
        total = sum(weights.values()) + (field.w0 if physical else self.action_w0)
        return {name: weight / total for name, weight in weights.items()}


def _anchors(perception, action, landmarks, existing=()):
    """Keep distinct physical and behavioral cues independently, in that order."""
    zeros = (0.0,) * perception.dimensions
    rows = []
    for side, index in enumerate((perception, action)):
        for key in _distinct(landmarks, index.vectors, existing):
            vector = index.vectors[key]
            coord = zeros + vector if side else vector + zeros
            rows.append({"name": f"{side}/{key}", "coord": coord, "value": 0.0})
        if side == 0:
            split = len(rows)
    return rows, split


def _distinct(keys, vectors, existing=()):
    """Multiple handles for the same perception must not split weak evidence."""
    seen = {vectors[key] for key in existing}
    for key in keys:
        if vectors[key] not in seen:
            seen.add(vectors[key])
            yield key


def with_credit(
    prior: AffinityField,
    perception: SemanticIndex,
    action: SemanticIndex,
    observations: SemanticIndex,
    landmarks: tuple[str, ...],
    *,
    threshold: float,
    temperature: float,
    neutral_cosine: float,
    independent: bool = False,
    action_cosine: float | None = None,
    read_filter: ReadFilter | None = None,
) -> AffinityField:
    """Compile a residual field once, before init_runtime. Use the original learning clock.

    A read compares both views. A write with no observation uses the same weights.
    With a consequence it updates the better-supported view. Landmark values start
    at zero and the original learned baseline remains intact throughout play.
    """
    if prior.learning is None or prior.credit is not None:
        raise ValueError("expected an ordinary learning field")
    if not isinstance(independent, bool):
        raise ValueError("independent must be a boolean")
    if read_filter is not None and (
        not independent or not isinstance(read_filter, ReadFilter)
    ):
        raise ValueError("read_filter requires independent credit and a ReadFilter")
    if (observations.model, observations.revision, observations.dimensions) != (
        perception.model,
        perception.revision,
        perception.dimensions,
    ):
        raise ValueError("incompatible observation encoder")
    world = combine_views(perception, action, 0.5)
    keys = world.catalog["objects"].keys()
    if keys != prior.coordinates.keys() or keys != world.vectors.keys():
        raise ValueError("credit views and prior must describe the same world")
    if not landmarks or len(set(landmarks)) != len(landmarks) or set(landmarks) - keys:
        raise ValueError("expected distinct indexed landmarks")
    landmarks = tuple(_distinct(landmarks, world.vectors))
    threshold = finite_number(threshold, "threshold")
    temperature = finite_number(temperature, "temperature")
    neutral_cosine = finite_number(neutral_cosine, "neutral_cosine")
    if action_cosine is not None and not independent:
        raise ValueError("action_cosine requires independent effects")
    action_cosine = (
        neutral_cosine
        if action_cosine is None
        else finite_number(action_cosine, "action_cosine")
    )
    if not -1 <= action_cosine <= 1:
        raise ValueError("invalid action_cosine")
    if not -2 <= threshold <= 2 or not -1 <= neutral_cosine <= 1 or temperature <= 0:
        raise ValueError("invalid credit parameters")

    # A query is (p, a)/sqrt(2). A landmark is (p, 0) or (0, a). Scale
    # temperature and neutral mass by the same geometry to compare view cosines.
    root = math.sqrt(2)
    w0 = math.exp((neutral_cosine - root) / temperature)
    action_w0 = math.exp((action_cosine - root) / temperature)
    if not w0 or not action_w0:
        raise ValueError("temperature is too small for this neutral cosine")
    anchors, split = _anchors(perception, action, landmarks)
    field = build(
        {
            "coordinates": world.vectors,
            "anchors": anchors,
            "tau": temperature / root,
            "w0": w0,
            "precompute": True,
        }
    )
    assert field is not None
    base = {key: resolve(key, prior) for key in keys}
    credit = Credit(
        base,
        perception,
        action,
        observations,
        tuple(landmarks),
        split,
        threshold,
        independent,
        action_w0,
        read_filter,
    )
    return replace(field, baseline=base, learning=prior.learning, credit=credit)


def prefill(config: PersonaConfig, scores: dict[str, float]) -> PersonaConfig:
    """Install a compiled initial surface before init_runtime without exact overrides.

    Live residuals start at zero. Geometry, update rules and read filters stay
    on the original credit field. Copy the scores so that NPCs remain independent.
    """
    field = config.affinity_field
    if not field or not field.credit or not field.credit.independent:
        raise ValueError("prefill requires independent credit")
    if scores.keys() != field.coordinates.keys():
        raise ValueError("initial scores must cover exactly the indexed world")
    base = {k: finite_number(v, "initial score") for k, v in scores.items()}
    if any(abs(v) > 1 for v in base.values()):
        raise ValueError("initial scores must be in [-1,1]")
    return replace(
        config,
        affinity_field=replace(
            field, baseline=base, credit=replace(field.credit, prior=base)
        ),
    )


def on_contact(runtime: PersonaRuntime, *items: str) -> PersonaRuntime:
    """Return the runtime to use for these experiences, before sending them to tick.

    Add only new, indexed, unpinned sources. No truth, outcome or future query is
    required. Preserve all prior state. When nothing changes return the input.
    Save credit.landmarks alongside affinity_values and affinity_pending.
    """
    field = runtime.config.affinity_field
    if not field or not field.credit or not field.credit.independent:
        raise ValueError("first contact requires independent credit")
    credit = field.credit
    if any(not isinstance(k, str) or k not in field.coordinates for k in items):
        raise ValueError("first contact requires indexed items")
    candidates = sorted(
        set(items) - set(credit.landmarks) - runtime.config.affinities.keys()
    )
    if not candidates:
        return runtime
    if credit.neighborhood is not None:
        # Compiled atlas directions are distinct. No pass over the vocabulary.
        anchors = tuple(Anchor(k, field.coordinates[k], 0.0) for k in candidates)
        extended = replace(
            field,
            anchors=field.anchors + anchors,
            credit=replace(
                credit,
                landmarks=credit.landmarks + tuple(candidates),
                split=credit.split + len(candidates),
            ),
        )
        return _extend(runtime, extended, anchors)
    new = tuple(_distinct(candidates, field.coordinates, credit.landmarks))
    if not new:
        return runtime

    assert credit.action is not None
    rows, split = _anchors(credit.perception, credit.action, new, credit.landmarks)
    if not rows:
        return runtime
    extra = build({"tau": field.tau, "anchors": rows})
    assert extra is not None and field.kernel_weights is not None

    def merge(old, added):
        return old[: credit.split] + added[:split] + old[credit.split :] + added[split:]

    extended = replace(
        field,
        credit=replace(
            credit, landmarks=credit.landmarks + new, split=credit.split + split
        ),
        anchors=merge(field.anchors, extra.anchors),
        kernel_weights={
            key: merge(field.kernel_weights[key], kernel(vec, extra))
            for key, vec in field.coordinates.items()
        },
    )
    return _extend(runtime, extended, extra.anchors)


def _extend(runtime, extended, anchors):
    # Copy the mutable episode, sharing the immutable geometry. Other NPCs keep
    # their original configuration and histories, including uncommitted evidence.
    state = deepcopy(runtime, {id(runtime.config): runtime.config})
    state.config = replace(runtime.config, affinity_field=extended)
    zeros = {anchor.name: 0.0 for anchor in anchors}
    state.affinity_values.update(zeros)
    if state.affinity_pending is not None:
        state.affinity_pending.update(zeros)
    return state
