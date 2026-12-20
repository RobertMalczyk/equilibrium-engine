"""Impact and delayed preference changes in the inn's real semantic field."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from engine.offers import consider
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona
from eval.affinity_demo import configs, meal, world


@pytest.fixture(scope="module")
def inn():
    profile = yaml.safe_load(Path("data/affinity/inn.yaml").read_text(encoding="utf-8"))
    profile["affinity_field"]["learning"]["impact"] = {"threshold": 0.5, "half_life": 9}
    return load_persona(
        "data/personas/lutek.yaml",
        "calibration/defaults.yaml",
        world().overlay(profile),
    )


def test_strong_outcome_at_threshold_changes_the_next_response(inn):
    rt, ordinary, control = map(init_runtime, (inn, configs()[0], inn))
    initial = rt.affinity("soup")
    events = [replace(meal(0, "stew", -1), intensity=0.5), meal(0, "soup")]
    first = tick(rt, 0, events)
    legacy = tick(ordinary, 0, events)
    tick(control, 0, [replace(events[0], context={}), events[1]])
    assert "impact" not in legacy.to_dict()["affinity"]
    assert first.to_dict()["affinity"]["impact"]["direct"] == [0]
    assert not any(rt.affinity_pending.values())
    assert first.eff_inputs["preference_match"][1].value == initial
    assert rt.affinity_values == ordinary.affinity_values
    assert rt.affinity("soup") < 0 < initial
    assert tick(rt, 1, meal(1, "soup")).selection.action == "neutral"
    assert tick(control, 1, meal(1, "soup")).selection.action == "positive_response"


def test_related_weak_outcomes_combine_only_at_the_shared_anchor(inn):
    rt, distant = init_runtime(inn), init_runtime(inn)
    start = rt.freeze()
    for t, item in enumerate(("stew", "soup")):
        tick(rt, t, meal(t, item, -0.25))
        tick(distant, t, meal(t, "bread" if t else "stew", -0.25))
        assert rt.affinity_values == start.affinity_values
        assert consider(rt, "soup").accepted

    third = tick(rt, 2, meal(2, "stew", -0.25))
    tick(distant, 2, meal(2, "stew", -0.25))
    impact = third.to_dict()["affinity"]["impact"]
    assert impact["threshold"] == 0.5
    assert -0.5 < impact["before"]["m01"] < 0
    assert set(impact["released"]) == {"m01"}
    assert impact["released"]["m01"] <= -0.5
    assert impact["after"]["m01"] == rt.affinity_pending["m01"] == 0
    assert not consider(rt, "soup").accepted
    assert distant.affinity_values == start.affinity_values


def test_idle_ticks_halve_pending_evidence_and_prevent_sparse_learning(inn):
    rt = init_runtime(inn)
    start = rt.freeze()
    for t in range(0, 40, 4):
        tick(rt, t, meal(t, "stew", -0.25))
        pending = rt.affinity_pending["m01"]
        assert -0.5 < pending < 0
        for idle in range(t + 1, t + 4):
            tick(rt, idle)
        assert rt.affinity_pending["m01"] == pytest.approx(pending / 2)
        assert rt.affinity_values == start.affinity_values


def test_impact_scales_raw_intensity_independently_of_expectations(inn):
    event = RawEvent(
        t=0,
        type="meal_restored_health",
        item="stew",
        intensity=0.75,
        context={"affinity_impact": 0.8},
    )
    pending = []
    for expected in (-1, 1):
        values = {**init_runtime(inn).affinity_values, "m01": expected}
        rt = init_runtime(inn, {"affinity_values": values})
        control = init_runtime(inn, {"affinity_values": values})
        weight = rt.explain_affinity("stew")["anchors"]["m01"]["weight"]
        tick(rt, 0, event)
        tick(control, 0)
        assert rt.affinity_values == control.affinity_values
        assert rt.affinity_pending["m01"] == pytest.approx(0.8 * 0.75 * 0.8 * weight)
        pending.append(rt.affinity_pending)
    assert pending[0] == pending[1]


def test_pins_unknowns_and_impact_without_an_outcome_leave_no_evidence(inn):
    rt = init_runtime(replace(inn, affinities={"stew": -0.75}))
    start = rt.freeze()
    events = [
        meal(0, "stew", 0.25),
        meal(0, "unknown", -1),
        replace(meal(0, "soup"), context={"affinity_impact": 1}),
        replace(meal(0, "bread", 0), type="food_poisoning"),
    ]
    assert not tick(rt, 0, events).affinity_experiences
    assert rt.affinity_values == start.affinity_values
    assert rt.affinity_pending == start.affinity_pending
    assert rt.affinity("stew") == -0.75


def test_weak_inputs_cancel_before_release_and_do_not_dilute_strong_input(inn):
    strong = meal(1, "bread", 1)
    events = [meal(1, "stew", -0.4), strong, meal(1, "stew", 0.4)]
    forward, reverse, control = (init_runtime(inn) for _ in range(3))
    for rt in (forward, reverse, control):
        tick(rt, 0, meal(0, "stew", -0.4))
    for rt, batch in ((forward, events), (reverse, events[::-1]), (control, [strong])):
        trace = tick(rt, 1, batch)
        assert not trace.to_dict()["affinity"]["impact"]["released"]
    assert forward.affinity_values == reverse.affinity_values == control.affinity_values
    assert (
        forward.affinity_pending == reverse.affinity_pending == control.affinity_pending
    )
    # Even uncancelled weak input must stay out of the strong event's budget.
    tick(forward, 2, [meal(2, "stew", 0.3), meal(2, "bread", 1)])
    tick(control, 2, meal(2, "bread", 1))
    assert forward.affinity_pending != control.affinity_pending
    assert forward.affinity_values == control.affinity_values


def test_save_mid_sequence_copies_values_and_pending_evidence(inn):
    original = init_runtime(inn)
    tick(original, 0, meal(0, "bread", 1))
    tick(original, 1, meal(1, "stew", -0.25))
    tick(original, 2, meal(2, "soup", -0.25))
    snapshot = original.freeze()
    assert snapshot.affinity_values is not original.affinity_values
    assert snapshot.affinity_pending is not original.affinity_pending
    saved = json.loads(
        json.dumps(
            {
                "affinity_values": original.affinity_values,
                "affinity_pending": original.affinity_pending,
            }
        )
    )
    restored = init_runtime(inn, saved)
    assert restored.affinity_values is not saved["affinity_values"]
    assert restored.affinity_pending is not saved["affinity_pending"]
    values_only = init_runtime(inn, {"affinity_values": saved["affinity_values"]})
    for rt in (original, restored, values_only):
        tick(rt, 3, meal(3, "stew", -0.25))
    assert (
        original.affinity_values
        == restored.affinity_values
        != values_only.affinity_values
    )
    assert original.affinity_pending == restored.affinity_pending
    assert snapshot.affinity_values == saved["affinity_values"]
    assert snapshot.affinity_pending == saved["affinity_pending"]
