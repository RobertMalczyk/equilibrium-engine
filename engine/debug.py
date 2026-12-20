"""DebugTrace contract (Mpom) + clamp re-export.

CONTRACT -- single source of truth for the trace format. The serialized field set and
order below are FROZEN; changing them invalidates every golden trace and is a conscious
RITUAL: bump ``TRACE_VERSION`` and re-baseline goldens with GOLDEN_REGEN=1 in the same
change. Never edit the field roster ad hoc.

TRACE_VERSION = 1.

Per-tick field roster (FROZEN order; exactly the intermediate results of spec section 7):
    t, event, snapshot, derived_pre, eff_inputs, delta, state_after_commit, derived_post,
    potentials, urges, selection, state_after_post.
Optional sparse extensions after the base roster include burst_latched, moral_ledger,
affinity and people_field. A legacy configuration emits none of the field extensions.
Whole-scenario wrapper: trace_version, persona, scenario, dt, ticks[].

Serialization rules (determinism, bit-for-bit):
  * Field order is the insertion order of ``to_dict`` below -- NOT alphabetical.
  * Nested maps over states/relations/potentials are emitted in canonical order
    (GLOBAL_STATES, RELATION_DIMS, POTENTIAL_NAMES) so dict ordering never leaks in.
  * EVERY float is rounded via ``round(x, FLOAT_NDIGITS)`` at emit time -- not only when
    comparing. ``to_dict`` is the one rounding gate and ``to_json``/``to_markdown`` both go
    through it, so every emitted form (JSON, Markdown) is uniformly rounded. The engine
    itself never rounds; rounding is a serialization concern only.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

from engine.affinity_field import Experience, ImpactGate
from engine.people_field import Step
from engine.schema import (
    GLOBAL_STATES,
    POTENTIAL_NAMES,
    RELATION_DIMS,
    ActionSelection,
    DerivedSnapshot,
    EffectiveInputVector,
    RawEvent,
    Snapshot,
    StateDelta,
)

# Number of decimal digits kept in serialized traces. This is a *serialization*
# precision knob, not an engine equation parameter; the engine itself never rounds.
FLOAT_NDIGITS = 9

# Trace format version: bump only with a conscious golden-trace re-baseline.
TRACE_VERSION = 1


def _round(x: float) -> float:
    return round(float(x), FLOAT_NDIGITS)


def _global_map(m: dict[str, float]) -> dict[str, float]:
    return {k: _round(m[k]) for k in GLOBAL_STATES if k in m}


def _relations_map(rel: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for src in sorted(rel):
        out[src] = {d: _round(rel[src][d]) for d in RELATION_DIMS if d in rel[src]}
    return out


def _potentials_map(p: dict[str, float]) -> dict[str, float]:
    return {k: _round(p[k]) for k in POTENTIAL_NAMES if k in p}


def _event_dict(ev: Optional[RawEvent]) -> Optional[dict]:
    if ev is None:
        return None
    return {
        "type": ev.type,
        "t": ev.t,
        "source": ev.source,
        "target": ev.target,
        "item": ev.item,
        "topic": ev.topic,
        "faction": ev.faction,
        "intensity": _round(ev.intensity),
        "context": dict(sorted(ev.context.items())),
    }


def _inputs_dict(eff: EffectiveInputVector) -> dict[str, object]:
    out: dict[str, object] = {}
    for name in sorted(eff):
        dicts = [
            {
                "value": _round(si.value),
                "cls": si.cls.value,
                "source": si.source,
                "target": si.target,
                "polarity": si.polarity.value,
            }
            for si in eff[name]
        ]
        # M-MEM: a channel carrying ONE input serializes as the bare object (byte-identical with pre-M-MEM
        # traces); SEVERAL inputs (multi-source tick) serialize as a list. Channels always have >=1 input.
        out[name] = dicts[0] if len(dicts) == 1 else dicts
    return out


def _derived_dict(d: DerivedSnapshot) -> dict:
    return {
        "affective_bias": {k: _round(v) for k, v in sorted(d.affective_bias.items())},
        "negative_bias": {k: _round(v) for k, v in sorted(d.negative_bias.items())},
        "irritability": _round(d.irritability),
        "effective_self_control": _round(d.effective_self_control),
        "dissatisfaction": _round(d.dissatisfaction),
        "urge_boredom": _round(d.urge_boredom),
        "urge_fatigue": _round(d.urge_fatigue),
    }


def _delta_dict(delta: StateDelta) -> dict:
    return {
        "global": {k: _round(v) for k, v in sorted(delta.global_.items())},
        "relations": {
            src: {d: _round(v) for d, v in sorted(dims.items())}
            for src, dims in sorted(delta.relations.items())
        },
    }


def _selection_dict(sel: ActionSelection) -> dict:
    return {
        "action": sel.action,
        "score": _round(sel.score),
        "kind": sel.kind.value,
        "interrupted": sel.interrupted,
        "post_effects": _delta_dict(sel.post_effects),
        "explanation": sel.explanation,
    }


def _ledger_dict(ledger) -> dict:
    """M-J.4: canonical (sorted-id, fixed-field) serialization of the MoralLedger. Emitted ONLY when the
    ledger is non-empty (see TickTrace.to_dict), so legacy traces are byte-identical."""

    def _secret(s) -> dict:
        return {
            "id": s.id,
            "owner_id": s.owner_id,
            "topic": s.topic,
            "category": s.category,
            "hidden_from": list(s.hidden_from),
            "known_by": list(s.known_by),
            "rumor_by": {k: _round(v) for k, v in sorted(s.rumor_by.items())},
            "created_at": s.created_at,
            "stakes": _round(s.stakes),
            "moral_weight": _round(s.moral_weight),
            "harm_to_target": _round(s.harm_to_target),
            "target_right_to_know": _round(s.target_right_to_know),
            "responsibility": _round(s.responsibility),
            "justification": _round(s.justification),
            "protected_target_id": s.protected_target_id,
            "harmed_target_id": s.harmed_target_id,
            "salience": _round(s.salience),
            "exposure_risk": _round(s.exposure_risk),
            "unresolvedness": _round(s.unresolvedness),
            "confession_threshold": _round(s.confession_threshold),
        }

    def _lie(li) -> dict:
        return {
            "id": li.id,
            "liar_id": li.liar_id,
            "target_id": li.target_id,
            "secret_id": li.secret_id,
            "lie_type": li.lie_type,
            "complexity": _round(li.complexity),
            "plausibility": _round(li.plausibility),
            "consistency_debt": _round(li.consistency_debt),
            "maintenance_load": _round(li.maintenance_load),
            "detected_risk": _round(li.detected_risk),
            "last_reinforced_at": li.last_reinforced_at,
            "witnesses": list(li.witnesses),
        }

    return {
        "secrets": {
            sid: _secret(ledger.secrets[sid]) for sid in sorted(ledger.secrets)
        },
        "lies": {lid: _lie(ledger.lies[lid]) for lid in sorted(ledger.lies)},
    }


def _experiences(inputs: list[Experience]) -> list[dict]:
    return [
        {
            "entity": x.entity,
            "signal": _round(x.signal),
            "weights": {k: _round(v) for k, v in x.weights.items()},
        }
        for x in inputs
    ]


def _people_values(values: dict) -> dict:
    return {dim: {k: _round(v) for k, v in row.items()} for dim, row in values.items()}


@dataclass
class TickTrace:
    """All intermediate results of one tick (spec section 7). FROZEN field order."""

    t: int
    event: Optional[RawEvent]
    snapshot: Snapshot
    derived_pre: DerivedSnapshot
    eff_inputs: EffectiveInputVector
    delta: StateDelta
    state_after_commit: Snapshot
    derived_post: DerivedSnapshot
    potentials: dict[str, float]
    urges: dict[str, float]
    selection: ActionSelection
    state_after_post: Snapshot
    # spec section 8 burst: the latch is part of the observable trace (like mode). Emitted SPARSELY --
    # only when SET -- so traces/goldens of non-bursting runs stay byte-identical.
    burst_latched: bool = False
    affinity_experiences: list[Experience] = field(default_factory=list)
    people_step: Step | None = None
    affinity_impact: tuple[ImpactGate, dict[str, float]] | None = None

    def to_dict(self) -> dict:
        d = self._to_dict_base()
        if self.burst_latched:
            d["burst_latched"] = True
        # M-J.4: emit the end-of-tick ledger SPARSELY -- only when non-empty -- so legacy goldens are
        # byte-identical (the field roster gains a key only for runs that actually carry secrets/lies).
        if not self.state_after_post.moral_ledger.is_empty():
            d["moral_ledger"] = _ledger_dict(self.state_after_post.moral_ledger)
        if self.snapshot.affinity_values is not None:
            d["affinity"] = {
                "before": {
                    k: _round(v) for k, v in self.snapshot.affinity_values.items()
                },
                "experiences": _experiences(self.affinity_experiences),
                "after": {
                    k: _round(v)
                    for k, v in self.state_after_commit.affinity_values.items()
                },
            }
        if self.affinity_impact is not None:
            gate, released = self.affinity_impact
            d["affinity"]["impact"] = {
                "threshold": _round(gate.threshold),
                "decay": _round(gate.decay),
                "before": {
                    k: _round(v) for k, v in self.snapshot.affinity_pending.items()
                },
                "direct": [
                    i
                    for i, x in enumerate(self.affinity_experiences)
                    if abs(x.signal) >= gate.threshold
                ],
                "released": {k: _round(v) for k, v in released.items()},
                "after": {
                    k: _round(v)
                    for k, v in self.state_after_commit.affinity_pending.items()
                },
            }
        if self.people_step is not None:
            step = self.people_step
            d["people_field"] = {"first_meetings": _relations_map(step.seeds)}
            if self.snapshot.people_values is not None:
                d["people_field"].update(
                    before=_people_values(self.snapshot.people_values),
                    after=_people_values(self.state_after_commit.people_values),
                    experiences={
                        dim: _experiences(xs) for dim, xs in step.inputs.items() if xs
                    },
                )
        return d

    def _to_dict_base(self) -> dict:
        return {
            "t": self.t,
            "event": _event_dict(self.event),
            "snapshot": {
                "global": _global_map(self.snapshot.global_state),
                "relations": _relations_map(self.snapshot.relations),
                "mode": self.snapshot.mode.value,
            },
            "derived_pre": _derived_dict(self.derived_pre),
            "eff_inputs": _inputs_dict(self.eff_inputs),
            "delta": _delta_dict(self.delta),
            "state_after_commit": {
                "global": _global_map(self.state_after_commit.global_state),
                "relations": _relations_map(self.state_after_commit.relations),
            },
            "derived_post": _derived_dict(self.derived_post),
            "potentials": _potentials_map(self.potentials),
            "urges": {k: _round(v) for k, v in sorted(self.urges.items())},
            "selection": _selection_dict(self.selection),
            "state_after_post": {
                "global": _global_map(self.state_after_post.global_state),
                "relations": _relations_map(self.state_after_post.relations),
                "mode": self.state_after_post.mode.value,
            },
        }


@dataclass
class DebugTrace:
    """A whole-scenario trace: ordered ticks. Golden trace = ``to_json`` of this."""

    persona: str
    scenario: str
    dt: float
    ticks: list[TickTrace] = field(default_factory=list)

    def emit(self, tick: TickTrace) -> None:
        self.ticks.append(tick)

    def to_dict(self) -> dict:
        return {
            "trace_version": TRACE_VERSION,
            "persona": self.persona,
            "scenario": self.scenario,
            "dt": _round(self.dt),
            "ticks": [t.to_dict() for t in self.ticks],
        }

    def to_json(self) -> str:
        # sort_keys=False: we rely on our explicit, frozen field order above.
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False, sort_keys=False)

    def to_markdown(self) -> str:
        lines = [
            f"# DebugTrace {self.persona} / {self.scenario} (dt={_round(self.dt)})",
            "",
        ]
        for tk in self.ticks:
            d = tk.to_dict()
            sel = d["selection"]
            lines.append(f"## tick t={d['t']}  ->  {sel['action']} ({sel['kind']})")
            lines.append("```json")
            lines.append(json.dumps(d, indent=2, ensure_ascii=False))
            lines.append("```")
            lines.append("")
        return "\n".join(lines)
