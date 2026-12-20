"""Gameplay checks for the live object field, from YAML through selection and replay."""

import json
from dataclasses import replace

import pytest

from engine.affinity_field import build
from engine.runtime import init_runtime
from engine.schema import RawEvent, Scenario
from engine.simulation import run_scenario, tick
from engine.yaml_io import load_scenario
from eval.affinity_demo import configs, meal, play


def test_world_outcome_can_arrive_ticks_after_the_meal():
    scenario = load_scenario("data/affinity/delayed.yaml")
    cfg, static, _ = configs()
    _, live = run_scenario(cfg, scenario)
    _, control = run_scenario(static, scenario)
    assert (
        live.ticks[0].snapshot.affinity_values == live.ticks[3].snapshot.affinity_values
    )
    assert live.ticks[3].affinity_experiences[0].signal == -1
    assert live.ticks[4].eff_inputs["preference_match"][0].value < 0
    assert live.ticks[4].selection.action != control.ticks[4].selection.action
    assert live.ticks[7].eff_inputs["preference_match"][0].value > 0
    assert live.ticks[7].selection.action == control.ticks[7].selection.action
    # A specific outcome replaces the configured type default. Zero cancels learning.
    event = replace(scenario.events[1], context={"affinity_experience": 0.0})
    assert not tick(init_runtime(cfg), 3, event).affinity_experiences


def test_transfer_changes_the_real_action_with_mood_held_fixed():
    bad = {"item": "stew", "outcome": -1}
    good = {"item": "stew", "outcome": 1}
    steps = [bad, bad, {"item": "soup", "outcome": 0}, good, good]
    result = play(steps)
    start, first, second, tasted, _, recovered = result["frames"]
    assert start["probe"] == start["baseline"] == "positive_response"
    assert first["used"] == start["values"]["stew"]
    assert first["action"] == first["control"]
    assert second["used"] == first["values"]["stew"]
    assert second["values"]["soup"] < 0 < start["values"]["soup"]
    assert abs(second["values"]["bread"] - start["values"]["bread"]) < 0.001
    assert second["probe"] != second["baseline"]
    assert tasted["used"] == second["values"]["soup"]
    assert tasted["action"] != tasted["control"]
    assert recovered["probe"] == recovered["baseline"]
    assert play(steps) == result


def test_semantic_view_uses_real_anchor_memory_and_queries_are_read_only():
    result = play([{"item": "stew", "outcome": -1}])
    field = result["field"]
    points = {p["id"]: p for p in field["points"]}
    assert len(points) == len(configs()[0].affinity_field.coordinates)
    assert points["stew"]["current"] < 0 < points["stew"]["start"]
    assert points["bread"]["current"] == result["frames"][-1]["values"]["bread"]
    assert points["soup"]["similarity"]["stew"] > points["bread"]["similarity"]["stew"]


def test_multi_event_snapshot_and_target_filter_both_use_the_previous_values():
    cfg, _, _ = configs()
    rt = init_runtime(replace(cfg, filter_weights={"affinity": {"valence_gain": 0.7}}))
    start = rt.affinity("soup")
    t0 = tick(rt, 0, [meal(0, "stew", -1), meal(0, "soup")])
    after = rt.affinity("soup")
    assert after < 0 < start
    assert t0.eff_inputs["preference_match"][1].value == start * (1 + 0.7 * start)
    assert t0.snapshot.affinity_values != t0.state_after_commit.affinity_values
    assert t0.state_after_commit.affinity_values == rt.affinity_values
    t1 = tick(rt, 1, meal(1, "soup"))
    assert t1.eff_inputs["preference_match"][0].value == after * (1 + 0.7 * after)
    assert t1.snapshot.affinity_values == t0.state_after_commit.affinity_values
    assert t0.state_after_commit.affinity_values != rt.affinity_values


def test_personal_memory_save_restore_and_explanation():
    cfg, static, _ = configs()
    a, b = init_runtime(cfg), init_runtime(cfg)
    tick(a, 0, meal(0, "stew", -1))
    assert a.affinity("soup") < 0 < b.affinity("soup")
    assert b.affinity("soup") == init_runtime(static).affinity("soup")
    saved = json.loads(json.dumps(a.affinity_values))
    c = init_runtime(cfg, {"affinity_values": saved})
    assert c.affinity("soup") == a.affinity("soup")
    detail = c.explain_affinity("soup")
    parts = detail["anchors"].values()
    assert detail["source"] == "learned"
    assert sum(x["weight"] * x["current"] for x in parts) == pytest.approx(
        c.affinity("soup")
    )
    assert sum(x["weight"] * x["authored"] for x in parts) == pytest.approx(
        b.affinity("soup")
    )
    tick(c, 1, meal(1, "bread", 1))
    assert a.affinity_values == saved != c.affinity_values
    assert init_runtime(static).explain_affinity("soup")["source"] == "static"
    with pytest.raises(ValueError, match="affinity_values"):
        init_runtime(cfg, {"affinity_values": {"other": 1.0}})
    with pytest.raises(ValueError, match="affinity_values"):
        init_runtime(cfg, {"affinity_values": dict(saved, m02=float("nan"))})


def test_exact_pin_unknowns_and_unrated_meals_have_no_spillover():
    cfg, static, _ = configs()
    rt = init_runtime(replace(cfg, affinities={"stew": -0.75}))
    before = rt.freeze().affinity_values
    trace = tick(
        rt,
        0,
        [
            meal(0, "stew", 1),
            meal(0, "ghost", -1),
            RawEvent(t=0, type="food_given", item="bread"),
        ],
    )
    assert rt.affinity_values == before
    assert trace.affinity_experiences == []
    assert rt.explain_affinity("stew") == {"source": "exact", "value": -0.75}
    assert rt.explain_affinity("ghost") == {"source": "neutral", "value": 0.0}
    assert rt.affinity(None) == 0.0
    off = init_runtime(static)
    assert off.affinity_values is None
    assert "affinity" not in tick(off, 0, meal(0, "stew", -1)).to_dict()


def test_explicit_activity_outcome_credits_the_object_once():
    cfg, _, _ = configs()
    rt = init_runtime(cfg)
    event = RawEvent(
        t=0,
        type="activity_result",
        item="bread",
        intensity=0.5,
        context={"object_id": "stew", "affinity_experience": -0.8},
    )
    before = rt.affinity("stew")
    result = tick(rt, 0, event)
    assert not result.eff_inputs
    assert rt.affinity("stew") < before
    (credit,) = result.to_dict()["affinity"]["experiences"]
    assert credit["entity"] == "stew" and credit["signal"] == -0.4
    assert credit["weights"]["m01"] > credit["weights"]["m02"]


def test_all_outcomes_in_trace_and_bit_identical_replay():
    cfg, _, _ = configs()
    events = (meal(0, "stew", -1), meal(0, "bread", 1), meal(1, "soup"))
    scenario = Scenario("dinner", cfg.id, {}, events)
    _, trace = run_scenario(cfg, scenario, n_ticks=8)
    _, again = run_scenario(cfg, scenario, n_ticks=8)
    assert trace.to_json() == again.to_json()
    first, second, *_ = trace.to_dict()["ticks"]
    assert [x["entity"] for x in first["affinity"]["experiences"]] == ["stew", "bread"]
    assert first["affinity"]["after"] == second["affinity"]["before"]
    reverse = replace(scenario, events=tuple(reversed(events)))
    a, _ = run_scenario(cfg, scenario)
    b, _ = run_scenario(cfg, reverse)
    assert a.affinity_values == b.affinity_values


@pytest.mark.parametrize(
    "value", [None, float("nan"), float("inf"), -1.01, 1.01, True, "bad"]
)
def test_invalid_experience_fails_before_commit(value):
    cfg, _, _ = configs()
    rt = init_runtime(cfg)
    before = rt.freeze()
    with pytest.raises(ValueError, match="affinity_experience"):
        tick(rt, 0, [meal(0, "bread", 1), meal(0, "stew", value)])
    assert rt.freeze() == before and not rt.history_log


@pytest.mark.parametrize(
    "invalid",
    [
        {"tau": float("nan")},
        {"w0": float("inf")},
        {"coordinates": {"x": [float("inf")]}},
        {"anchors": [{"name": "x", "value": 0}] * 2},
        {"learning": {"rate": 1.1, "half_life": 1}},
        {"learning": {"rate": 0.1, "half_life": 0}},
        {"learning": {}},
        {"learning": {"rate": 1, "half_life": 1, "outcomes": {"poison": -2}}},
        {"baseline": {"x": -1}},
    ],
)
def test_bad_field_configuration_rejected(invalid):
    raw = {
        "tau": 0.1,
        "coordinates": {"x": [1]},
        "anchors": [{"name": "x", "value": 0}],
    }
    with pytest.raises(ValueError):
        build(raw | invalid)
