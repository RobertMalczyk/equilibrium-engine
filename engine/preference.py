"""Compile learned pairwise preferences to the existing affinity field, once per NPC.

This module needs neither a text encoder nor a numerical fitting library.
World objects and training memories must already use the same frozen encoder.
"""

from __future__ import annotations

import math

from engine.affinity_field import finite_number
from engine.clamp import clamp_signed
from engine.semantic import SemanticIndex


def learned_overlay(
    bank: SemanticIndex, world: SemanticIndex, model: dict, traits: dict
) -> dict:
    """Return param_overrides for load_persona. Caller keeps exact ratings separate."""
    for index in (bank, world):
        if [index.model, index.revision, index.dimensions] != model["encoder"]:
            raise ValueError("preference field: incompatible encoder")
    memories = bank.catalog["memories"]
    if set(memories) != set(model["anchors"]) or set(memories) != set(bank.vectors):
        raise ValueError("preference field: incompatible memory bank")
    objects = world.catalog["objects"]
    if set(objects).intersection(memories):
        raise ValueError("preference field: object and memory IDs overlap")
    centered = {}
    for name, mean in model["mean"].items():
        if name not in traits:
            raise ValueError(f"preference field: missing trait {name}")
        value = finite_number(traits[name], name)
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be in [0,1]")
        centered[name] = value - finite_number(mean, name)
    anchors = []
    for key, weights in model["anchors"].items():
        if weights["slopes"].keys() != centered.keys():
            raise ValueError("preference field: incompatible trait weights")
        delta = math.fsum(
            centered[t] * finite_number(s, t) for t, s in weights["slopes"].items()
        )
        base = finite_number(weights["shared"], key)
        anchors.append({"name": key, "value": clamp_signed(base + delta)})
    joined = SemanticIndex(
        world.model,
        world.revision,
        world.dimensions,
        {"objects": objects, "memories": memories},
        {k: world.vectors[k] for k in objects} | bank.vectors,
    )
    return joined.overlay(
        {
            "affinity_field": {
                "anchors": anchors,
                "tau": model["tau"],
                "w0": model["w0"],
                "learning": dict(model["learning"]),
            }
        }
    )
