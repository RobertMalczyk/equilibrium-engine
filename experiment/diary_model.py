"""Fit a shared response field across writers, then adapt it from a short prefix.

A signed observation here is supervision for offline fitting. In particular,
a refusal is never sent to the game as an experienced negative outcome.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from statistics import fmean

from engine.affinity_field import (
    AffinityField,
    Learning,
    advance,
    build,
    experiences,
    initial_values,
    resolve,
)
from engine.schema import RawEvent

TEMPERATURES = (0.25, 0.1, 0.035)
SHRINK = 0.5
# Same learning rate and numerical half-life as the inn demo. Here a step
# is one reported appraisal. Calendar time between diary entries is unknown.
LIVE = Learning(decay=2 ** (-1 / 30), rate=0.5, outcomes={})


def field(index, anchors, tau):
    return build(
        {
            "coordinates": index.vectors,
            "anchors": [{"name": k, "value": v} for k, v in anchors.items()],
            "tau": tau,
            "w0": math.exp((0.25 - 1) / tau),
        }
    )


def probability(shared, key):
    """Linear scaling of a signed estimate. No probability calibration implied."""
    return (1 + resolve(key, shared)) / 2


def select_temperature(index, training):
    """Inner leave-one-writer-out selection. Give each validation writer equal weight."""
    losses = {t: [] for t in TEMPERATURES}
    for held, validation in training.items():
        others = {
            k: v
            for name, rows in training.items()
            if name != held
            for k, v in rows.items()
        }
        for tau in TEMPERATURES:
            shared = field(index, others, tau)
            losses[tau].append(
                fmean(
                    (probability(shared, key) - (1 + v) / 2) ** 2
                    for key, v in validation.items()
                )
            )
    scores = {t: fmean(values) for t, values in losses.items()}
    return min(scores, key=scores.get), scores


def clip(value):
    return min(1.0, max(0.0, value))


@dataclass(frozen=True)
class Profile:
    shared: AffinityField
    local: AffinityField
    rate: float
    personal_rate: float
    offset: float

    def predict(self, key):
        p = probability(self.shared, key)
        return {
            "rate": self.rate,
            "rate_prefix": (self.rate + self.personal_rate) / 2,
            "shared": p,
            "offset": clip(p + self.offset),
            "personal": clip(p + SHRINK * resolve(key, self.local)),
        }


def personalize(index, shared, prefix):
    """Learn deviations from the common expectation, rather than storing test answers."""
    rate = (1 + fmean(a.value for a in shared.anchors)) / 2
    individual = (1 + fmean(prefix.values())) / 2
    residuals = {k: (1 + v) / 2 - probability(shared, k) for k, v in prefix.items()}
    local = field(index, residuals, shared.tau)
    return Profile(shared, local, rate, individual, SHRINK * fmean(residuals.values()))


def live_replay(shared, past, later):
    """Run the game update on a separate copy. Observe each appraisal after scoring."""
    dynamic = replace(shared, learning=LIVE)
    values = initial_values(dynamic)
    predictions = {}
    for step, row in enumerate([*past, *later]):
        if step >= len(past):
            predictions[row.key] = (1 + resolve(row.key, dynamic, values=values)) / 2
        if row.kind == "appraisal":
            event = RawEvent(
                type="diary_appraisal",
                t=step,
                item=row.key,
                context={"affinity_experience": row.sign},
            )
            values = advance(dynamic, values, experiences(dynamic, {}, [event]))
    return predictions
