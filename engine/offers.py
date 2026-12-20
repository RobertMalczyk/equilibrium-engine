"""An opt-in choice between a perceived offer and the value of declining it.

The simulation's reactive selector handles the response to an actual event.
The game can ask this separate, read-only question *before* producing that event.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.affinity_field import finite_number
from engine.schema import PersonaRuntime, RawEvent


@dataclass(frozen=True)
class Evidence:
    memory: str
    weight: float
    value: float

    @property
    def contribution(self) -> float:
        return self.weight * self.value


@dataclass(frozen=True)
class Offer:
    item: str
    score: float
    alternative: float
    source: str
    evidence: tuple[Evidence, ...]
    prior: float = 0.0

    @property
    def accepted(self) -> bool:
        return self.score > self.alternative

    def outcome(
        self,
        t: int,
        signal: float,
        *,
        impact: float = 1.0,
        observation: str | None = None,
    ) -> RawEvent:
        """Credit the perception that led to the choice, even for delayed effects."""
        if not self.accepted:
            raise ValueError("a declined offer has no experienced outcome")
        if abs(finite_number(signal, "signal")) > 1:
            raise ValueError("signal must be in [-1, 1]")
        impact = finite_number(impact, "impact")
        if not 0 <= impact <= 1:
            raise ValueError("impact must be in [0, 1]")
        context = {"affinity_experience": signal}
        if impact != 1.0:
            context["affinity_impact"] = impact
        if observation is not None:
            if not isinstance(observation, str) or not observation:
                raise ValueError("expected an observation ID")
            context["affinity_observation"] = observation
        return RawEvent(
            type="offer_result",
            t=t,
            item=self.item,
            context=context,
        )


def consider(runtime: PersonaRuntime, item: str, *, alternative: float = 0.0) -> Offer:
    """Weigh the visible description alone. Ties leave the NPC with the alternative."""
    if not isinstance(item, str) or not item:
        raise ValueError("expected a perception ID")
    if abs(finite_number(alternative, "alternative")) > 1:
        raise ValueError("alternative must be in [-1, 1]")
    trace = runtime.explain_affinity(item)
    evidence = tuple(
        Evidence(k, part["weight"], part["current"])
        for k, part in trace.get("anchors", {}).items()
    )
    return Offer(
        item,
        trace["value"],
        alternative,
        trace["source"],
        evidence,
        trace.get("prior", 0.0),
    )
