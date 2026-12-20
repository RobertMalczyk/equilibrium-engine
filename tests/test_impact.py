"""Invariant and replay checks for optional time-dependent impact on affinity."""

import math
from dataclasses import replace

import pytest

from engine import affinity_field as af
from engine import people_field
from engine.offers import consider
from engine.runtime import init_runtime
from engine.simulation import tick
from eval.impact_demo import config, replay


def raw(spec):
    return {
        "tau": 0.1,
        "coordinates": {"one": [1, 0], "two": [0, 1]},
        "anchors": [{"name": "one", "value": 0}, {"name": "two", "value": 0}],
        "learning": {"rate": 0.5, "half_life": 100, "impact": spec},
    }


@pytest.mark.parametrize(
    "spec",
    [
        None,
        True,
        {},
        {"threshold": 0.5},
        {"threshold": -1, "half_life": 10},
        {"threshold": 0, "half_life": 10},
        {"threshold": 1.1, "half_life": 10},
        {"threshold": 0.5, "half_life": 0},
        {"threshold": 0.5, "half_life": math.inf},
        {"threshold": 0.5, "half_life": 1e300},
        {"threshold": True, "half_life": 1},
    ],
)
def test_bad_impact_spec(spec):
    with pytest.raises(ValueError, match="impact"):
        af.build(raw(spec))


def test_impact_gate_is_explicitly_for_object_field():
    cfg = raw({"threshold": 1, "half_life": 3})
    cfg["anchors"] = [{"name": "one", "values": {"trust": 0.5}}]
    cfg["learning"]["outcomes"] = {"help": {"trust": 1}}
    with pytest.raises(ValueError, match="only available for affinity_field"):
        people_field.build(cfg)


def test_same_elapsed_time_has_same_remaining_weak_trace():
    cfg = raw({"threshold": 1, "half_life": 3})
    for dt, n in [(3, 1), (1, 3), (0.25, 12)]:
        field = af.build(cfg, dt=dt)
        pending = {"one": -0.8, "two": 0.2}
        values = af.initial_values(field)
        with pytest.raises(ValueError, match="advance_impact"):
            af.advance(field, values, [])
        for _ in range(n):
            values, pending, released = af.advance_impact(field, values, pending, [])
            assert not released
        assert pending == pytest.approx({"one": -0.4, "two": 0.1})


def test_large_batch_and_direct_signal_use_one_bounded_update_per_anchor():
    field = af.build(raw({"threshold": 0.5, "half_life": 2}))
    start = af.initial_values(field)
    pending = af.initial_pending(field)
    hit = af.Experience("one", 0.25, {"one": 1, "two": 0})
    direct = replace(hit, signal=1.0)
    # A saturated release plus a direct pulse cannot exceed rate = 0.5.
    forward = [hit] * 100 + [direct]
    for inputs in (forward, forward[::-1]):
        values, rest, pulses = af.advance_impact(field, start, pending, inputs)
        assert values == {"one": 0.5, "two": 0.0}
        assert pulses == {"one": 1.0} and rest == pending
    assert start == pending == {"one": 0.0, "two": 0.0}
    # The boundary is inclusive. A pulse is consumed only once.
    values, rest, pulses = af.advance_impact(field, start, pending, [hit, hit])
    assert pulses == {"one": 0.5}
    assert values["one"] == 0.25
    after, _, again = af.advance_impact(field, values, rest, [])
    assert not again and after["one"] == values["one"] * field.learning.decay


@pytest.mark.parametrize("bad", [True, -0.01, 1.01, math.nan, math.inf, None, "0.3"])
def test_bad_event_impact_fails_before_commit(bad):
    rt = init_runtime(config())
    start = rt.freeze()
    choice = consider(rt, "cellar-source")
    with pytest.raises(ValueError, match="impact"):
        choice.outcome(1, -1, impact=bad)
    ok = choice.outcome(1, 1, impact=0.1)
    wrong = replace(ok, context={"affinity_experience": -1, "affinity_impact": bad})
    with pytest.raises(ValueError, match="affinity_impact"):
        tick(rt, 1, [ok, wrong])
    assert rt.freeze() == start and not rt.history_log


def test_offer_impact_defaults_to_one_and_zero_is_silent():
    rt = init_runtime(config())
    initial = rt.freeze()
    offer = consider(rt, "cellar-source")
    assert offer.outcome(0, -1).context == {"affinity_experience": -1}
    trace = tick(rt, 0, offer.outcome(0, -1, impact=0))
    assert trace.affinity_experiences == []
    assert rt.affinity_pending == initial.affinity_pending
    assert rt.affinity_values == initial.affinity_values
    small = offer.outcome(1, -1, impact=0.2)
    assert tick(rt, 1, small).affinity_experiences[0].signal == -0.2
    assert rt.affinity_values == initial.affinity_values
    assert rt.affinity_pending != initial.affinity_pending


def test_invalid_pending_saves_rejected():
    field = af.build(raw({"threshold": 0.5, "half_life": 2}))
    for saved in ([], {}, {"one": 0, "two": -0.5}, {"one": math.nan, "two": 0}):
        with pytest.raises(ValueError, match="affinity_pending"):
            af.initial_pending(field, saved)
    with pytest.raises(ValueError, match="affinity_pending"):
        af.initial_pending(None, {"one": 0})


def test_trained_field_four_weak_hits_and_one_large_impulse():
    impulse = replay(count=1, impact=0.8)
    fast = replay(count=4, impact=0.2)
    slow = replay(count=4, impact=0.2, gap=10)
    before = fast["start"]
    assert before == impulse["start"] == slow["start"]
    assert all(r["scores"] == before for r in slow["events"] + fast["events"][:3])
    last = fast["events"][-1]
    assert last["released"] == 1 and last["pulse"] < -0.5 and last["pending"] == 0
    assert impulse["events"][0]["direct"]
    assert impulse["events"][0]["scores"][0] < last["scores"][0] < before[0]
    assert last["scores"][1] < before[1]  # untried similar drink
    assert abs(last["scores"][-1] - before[-1]) < 1e-4
