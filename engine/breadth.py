"""Opt-in, trait-dependent reach of negative associations at read time."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import replace

from engine.affinity_field import finite_number
from engine.clamp import clamp_signed
from engine.schema import PersonaConfig


def shifts(
    traits: Mapping[str, float], *, scale: float, separate: bool = True
) -> tuple[float, float]:
    """Cosine midpoint reductions for things and activities. Positive means wider.

    These are design hypotheses for this game, not a fitted psychological model.
    The neutral profile (0.5 on each trait) preserves the original response.
    """
    scale = finite_number(scale, "breadth scale")
    if not 0 <= scale <= 1 or not isinstance(separate, bool):
        raise ValueError("expected breadth scale in [0,1] and boolean separate")

    def centered(key):
        value = finite_number(traits.get(key), key)
        if not 0 <= value <= 1:
            raise ValueError(f"{key} must be in [0,1]")
        return value - 0.5

    threat = 2 * centered("threat_sensitivity")
    if not separate:
        return scale * threat, scale * threat
    return (
        scale * clamp_signed(threat - centered("novelty_seeking")),
        scale * clamp_signed(threat + centered("reactivity")),
    )


def with_breadth(
    config: PersonaConfig, *, scale: float, separate: bool = True
) -> PersonaConfig:
    """Bind the existing NPC traits to an independent credit field before init_runtime.

    Only negative reads get a different neutral weight. The original weights
    remain in force for writing, collecting evidence and positive experiences.
    Calling this again replaces the setting instead of compounding it.
    """
    field = config.affinity_field
    if not field or not field.credit or not field.credit.independent:
        raise ValueError("breadth requires independent credit")
    offsets = shifts(config.traits, scale=scale, separate=separate)
    credit = field.credit
    temperature = (
        field.tau if credit.neighborhood is not None else math.sqrt(2) * field.tau
    )

    def adjusted(w0, offset):
        if not offset:
            return w0
        try:
            result = math.exp(math.log(w0) - offset / temperature)
        except OverflowError as exc:
            raise ValueError(
                "breadth exceeds the numerical range of the field"
            ) from exc
        if not 0 < result < math.inf:
            raise ValueError("breadth exceeds the numerical range of the field")
        return result

    weights = (
        (adjusted(field.w0, offsets[0]), adjusted(credit.action_w0, offsets[1]))
        if any(offsets)
        else None
    )
    return replace(
        config,
        affinity_field=replace(field, credit=replace(credit, negative_w0=weights)),
    )
