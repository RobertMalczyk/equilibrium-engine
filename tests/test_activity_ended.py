"""The world takes back an activity it has confirmed: `activity_ended`, the reply to `activity`."""

import pytest

from engine.runtime import init_runtime
from engine.schema import Mode, RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona


def event(kind, t, name="activity_ended"):
    context = {} if kind is None else {"kind": kind}
    return RawEvent(type=name, t=t, context=context)


def busy(kind="self_activity"):
    """A bored persona who has started an activity that the world confirmed."""
    config = load_persona("data/personas/edda.yaml", "calibration/defaults.yaml")
    runtime = init_runtime(config, {"global_state": {"boredom": 0.95}})
    for t in range(20):
        if runtime.mode == Mode.SEEKING:
            tick(runtime, t, event(kind, t, "activity"))
            break
        tick(runtime, t)
    assert (runtime.mode, runtime.active_action) == (Mode.BUSY, kind)
    return runtime, t + 1


@pytest.mark.parametrize("kind", ["self_activity", "external"])
def test_activity_stops_without_cooldown_and_relieves_nothing_more(kind):
    (lost, t), (kept, _) = busy(kind), busy(kind)
    trace = tick(lost, t, event(kind, t))
    tick(kept, t)
    assert trace.snapshot.mode == Mode.IDLE
    assert trace.event is None  # nothing to react to
    assert lost.active_action != kind and lost.engaged_novelty == 1.0
    assert not lost.cooldowns.get("mode")
    assert lost.global_state["boredom"] > kept.global_state["boredom"]
    assert lost.history_log[-1].type == "activity_ended"


def test_report_about_another_activity_changes_nothing():
    (one, t), (two, _) = busy(), busy()
    tick(one, t, event("external", t))
    tick(two, t)
    assert (one.mode, one.active_action) == (Mode.BUSY, "self_activity")
    assert one.global_state == two.global_state


def test_it_does_not_hide_what_else_happened_in_the_tick():
    insult = RawEvent(type="insult", t=0, source="ira")
    (one, t), (two, _) = busy(), busy()
    first = tick(one, t, [event("self_activity", t), insult])
    second = tick(two, t, [insult, event("self_activity", t)])
    assert first.event is insult and second.event is insult
    assert one.global_state == two.global_state


def test_kind_is_required():
    runtime, t = busy()
    with pytest.raises(ValueError, match="context.kind"):
        tick(runtime, t, event(None, t))
