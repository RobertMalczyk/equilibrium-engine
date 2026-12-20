"""People A. A category supplies a first impression, then the relationship is personal."""

import json
import math
from dataclasses import replace

import pytest

from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona
from eval.affinity_demo import social_report

OBJECT_FIELD = {
    "tau": 0.1,
    "coordinates": {"bob": [1]},
    "anchors": [{"name": "bob", "value": 0.2}],
    "learning": {"rate": 0.5, "half_life": 60},
}


def _config(live=True, **extra):
    field = {
        "tau": 0.1,
        "w0": 0.03,
        "coordinates": {
            "bob": [1, 0],
            "alex": [1, 0.05],
            "lily": [0, 1],
            "marta": [1, 0],
        },
        "anchors": [
            {
                "name": "noble",
                "coord": [1, 0],
                "values": {"trust": 0.6, "respect": 0.8},
            },
            {"name": "smith", "coord": [0, 1], "values": {"respect": 0.4}},
        ],
    }
    if live:
        field["learning"] = {
            "rate": 0.3,
            "half_life": 30,
            "outcomes": {"insult": {"trust": -1, "resentment": 1}},
        }
    return load_persona(
        "data/personas/lutek.yaml",
        "calibration/defaults.yaml",
        param_overrides={"people_field": field, **extra},
    )


def test_static_prior_affects_first_filter_then_personal_history_takes_over():
    rt = init_runtime(_config(live=False))
    assert rt.people_values is None
    cross = math.exp(-10)
    total = 1 + cross + 0.03
    prior = rt.first_impression("bob")
    assert prior == pytest.approx(
        {
            "trust": 0.6 / total,
            "respect": (0.8 + 0.4 * cross) / total,
            "resentment": 0,
        }
    )
    assert "bob" not in rt.relations
    first = tick(rt, 0, RawEvent(t=0, type="insult", source="bob", target="alex"))
    assert first.snapshot.relations["bob"] == prior
    assert first.derived_pre.affective_bias["bob"] > 0
    assert 0 < first.eff_inputs["insult"][0].value < 1
    assert rt.relations["bob"]["resentment"] > 0
    assert "alex" not in rt.relations and "lily" not in rt.relations
    second = tick(rt, 1, RawEvent(t=1, type="help", source="bob"))
    assert second.snapshot.relations["bob"] == first.state_after_post.relations["bob"]
    assert rt.first_impression("bob") == prior


def test_persistent_prior_uses_old_memory_and_preserves_personal_decay():
    base = _config()
    weight = 0.4
    cfg = replace(base, people_field=replace(base.people_field, prior_weight=weight))
    a = init_runtime(cfg, {"relations": {"marta": {"trust": 0.2}}})
    b = init_runtime(cfg, {"relations": {"marta": {"trust": 0.8}}})
    control = init_runtime(base, {"relations": {"marta": {"trust": 0.2}}})
    prior = a.first_impression("marta")["trust"]
    insult = RawEvent(t=0, type="insult", source="bob")
    ta, tb, tc = [tick(rt, 0, insult) for rt in (a, b, control)]
    assert ta.snapshot.relations["marta"]["trust"] == 0.2
    assert a.people_values == b.people_values == control.people_values
    decay = cfg.decay["trust"]
    trust = a.relations["marta"]["trust"]
    assert trust == pytest.approx(decay * 0.2 + (1 - decay) * weight * prior, abs=1e-14)
    assert control.relations["marta"]["trust"] == pytest.approx(decay * 0.2)
    assert b.relations["marta"]["trust"] - trust == pytest.approx(0.6 * decay)
    assert ta.to_dict()["people_field"]["first_meetings"].keys() == {"bob"}
    assert tb.to_dict()["people_field"] == tc.to_dict()["people_field"]
    next_prior = a.first_impression("marta")["trust"]
    assert next_prior < prior
    tick(a, 1)
    assert a.relations["marta"]["trust"] == pytest.approx(
        decay * trust + (1 - decay) * weight * next_prior, abs=1e-14
    )


def test_social_scenario_replays_and_a_strangers_help_builds_personal_trust():
    report = social_report()
    assert json.dumps(report) == json.dumps(social_report())
    learned, control = report["learning"], report["static"]
    assert learned["aleks_before"] == control["aleks_before"]
    biased = learned["aleks_after_bruno_insult"]["trust"]
    assert biased < learned["aleks_before"]["trust"]
    assert biased < learned["aleks_after_personal_help"]["trust"]
    assert learned["response_to_help"] != control["response_to_help"]
    assert learned["iga_after_bruno_insult"]["resentment"] < 0.001


def test_unknown_source_keeps_legacy_relation_dynamics():
    rt = init_runtime(_config())
    assert rt.first_impression("stranger") == {}
    trace = tick(rt, 0, RawEvent(t=0, type="insult", source="stranger"))
    assert "stranger" not in trace.snapshot.relations
    assert trace.eff_inputs["insult"][0].value == 1
    assert rt.relations["stranger"]["resentment"] > 0
    assert rt.people_values == trace.snapshot.people_values


def test_prior_transfers_to_a_similar_stranger_on_the_next_tick_only():
    cfg = _config()
    rt, control = init_runtime(cfg), init_runtime(cfg)
    prior = control.first_impression("alex")
    insult = RawEvent(t=0, type="insult", source="bob", intensity=0.5)
    simultaneous = tick(control, 0, [insult, RawEvent(t=0, type="help", source="alex")])
    assert simultaneous.snapshot.relations["alex"] == prior
    first = tick(rt, 0, insult)
    assert first.snapshot.people_values != first.state_after_commit.people_values
    assert rt.people_values == simultaneous.state_after_commit.people_values
    assert "alex" not in rt.relations

    # One partial-strength, unsigned update. Trust moves toward zero.
    credit = 0.3 * 0.5 / (1 + math.exp(-10) + 0.03)
    assert rt.people_values["trust"]["noble"] == pytest.approx(0.6 * (1 - credit))
    assert rt.people_values["resentment"]["noble"] == pytest.approx(credit)
    changed = rt.first_impression("alex")
    assert changed["trust"] < prior["trust"]
    assert changed["resentment"] > prior["resentment"]
    assert changed["respect"] == prior["respect"]
    assert rt.first_impression("lily")["resentment"] < changed["resentment"] / 100
    second = tick(rt, 1, RawEvent(t=1, type="help", source="alex"))
    assert second.snapshot.relations["alex"] == changed
    assert second.snapshot.people_values == first.state_after_commit.people_values
    assert second.snapshot.people_values != rt.people_values
    assert second.eff_inputs["help"][0].value < simultaneous.eff_inputs["help"][0].value


def test_known_sources_teach_without_reading_bias_or_the_primary_election():
    cfg = _config()
    a = init_runtime(cfg, {"relations": {"marta": {"resentment": 1}}})
    b = init_runtime(cfg, {"relations": {"marta": {"trust": 1, "respect": 1}}})
    events = [RawEvent(t=0, type="insult", source=name) for name in ("marta", "lily")]
    ta, tb = tick(a, 0, events), tick(b, 0, events)
    assert ta.snapshot.relations["marta"]["resentment"] == 1
    assert tb.snapshot.relations["marta"]["trust"] == 1
    assert ta.event.source == "marta" and tb.event.source == "lily"
    assert ta.eff_inputs["insult"][0].value != tb.eff_inputs["insult"][0].value
    assert a.people_values == b.people_values
    grudge = a.people_values["resentment"]
    assert grudge["noble"] == pytest.approx(grudge["smith"])
    assert grudge["noble"] > 0


def test_object_and_person_with_the_same_id_have_independent_memory():
    cfg = _config(affinity_field=OBJECT_FIELD)
    a, b = init_runtime(cfg), init_runtime(cfg)
    tick(
        a,
        0,
        RawEvent(
            t=0, type="food_given", item="bob", context={"affinity_experience": -1}
        ),
    )
    assert a.affinity("bob") < b.affinity("bob")
    assert a.people_values == b.people_values
    assert "bob" not in a.relations
    tick(b, 0, RawEvent(t=0, type="insult", source="bob"))
    assert b.affinity("bob") == init_runtime(cfg).affinity("bob")
    assert a.people_values == init_runtime(cfg).people_values != b.people_values


def test_saved_memory_and_snapshots_do_not_alias_runtime():
    cfg = _config()
    rt = init_runtime(cfg)
    first = tick(rt, 0, RawEvent(t=0, type="insult", source="marta"))
    saved = json.loads(json.dumps(rt.people_values))
    restored = init_runtime(cfg, {"people_values": saved})
    assert restored.first_impression("alex") == rt.first_impression("alex")
    tick(restored, 1, RawEvent(t=1, type="insult", source="bob"))
    assert restored.people_values != rt.people_values == saved
    assert first.state_after_commit.people_values == saved
    assert (
        first.state_after_commit.people_values["trust"] is not rt.people_values["trust"]
    )
    saved["trust"]["noble"] = -0.5
    with pytest.raises(ValueError):
        init_runtime(cfg, {"people_values": saved})


def test_bad_object_outcome_cannot_partially_commit_a_first_encounter():
    rt = init_runtime(_config(affinity_field=OBJECT_FIELD))
    before = rt.freeze()
    with pytest.raises(ValueError, match="affinity_experience"):
        tick(
            rt,
            0,
            [
                RawEvent(t=0, type="insult", source="bob"),
                RawEvent(
                    t=0,
                    type="food_given",
                    item="bob",
                    context={"affinity_experience": 5},
                ),
            ],
        )
    assert rt.freeze() == before and not rt.history_log


@pytest.mark.parametrize(
    "values, outcomes",
    [
        ({"trust": -0.5}, {"resentment": 1}),
        ({"respect": 1.1}, {"trust": -1}),
        ({"trust": 0.6}, {"trust": -1.1}),
        ({"trust": 0.6}, {"respect": float("nan")}),
        ({"trust": 0.6}, {"reputation": 1}),
    ],
)
def test_invalid_person_components_fail_at_load(values, outcomes):
    with pytest.raises(ValueError, match="people_field"):
        _config(
            people_field={
                "tau": 0.1,
                "coordinates": {"bob": [1]},
                "anchors": [{"name": "bob", "values": values}],
                "learning": {
                    "half_life": 30,
                    "rate": 0.5,
                    "outcomes": {"insult": outcomes},
                },
            }
        )
