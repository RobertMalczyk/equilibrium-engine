"""An NPC can act on mixed evidence, make mistakes and generalize the consequences."""

from dataclasses import replace

import pytest
import yaml

from engine.offers import consider
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick
from eval.cup_demo import DATA, play, report, setup

BAD = {"item": "c2", "outcome": -1}


def test_only_perceptions_and_memories_are_indexed():
    index = load_index(DATA / "cellar.minilm.json")
    assert index.catalog == yaml.safe_load(
        (DATA / "cellar.yaml").read_text(encoding="utf-8")
    )
    cfg, options, memories = setup()
    assert options.keys() == cfg.affinity_field.coordinates.keys()
    assert not options.keys() & (cfg.affinities.keys() | memories.keys())
    assert all(
        "poison" not in text.lower() for text in index.catalog["objects"].values()
    )
    assert set(index.catalog) == {"objects", "memories"}


def test_ambiguous_offer_is_read_only_and_contains_opposing_evidence():
    rt = init_runtime(setup()[0])
    before = rt.freeze()
    choice = consider(rt, "c2")
    assert choice.source == "learned" and choice.accepted
    impacts = {e.memory: e.contribution for e in choice.evidence}
    assert impacts["a1"] > 0.1 and impacts["a2"] < -0.1
    assert sum(impacts.values()) == pytest.approx(choice.score)
    assert consider(rt, "c1").score > choice.score > 0 > consider(rt, "c3").score
    assert not consider(rt, "c2", alternative=choice.score).accepted
    assert rt.freeze() == before
    assert not rt.history_log


def test_the_same_observation_can_be_a_mistake_in_one_world():
    positive = play([{"item": "c2", "outcome": 1}])["history"][0]
    negative = play([BAD])["history"][0]
    assert positive["score"] == negative["score"]
    assert positive["accept"] and negative["accept"]
    assert negative["after"] < negative["score"] < positive["after"]
    # Nothing about c2 dictates the action. Keep the geometry and change only the past.
    cfg = setup()[0]
    other = init_runtime(cfg)
    values = {**other.affinity_values, "a1": 0.1}
    wary = init_runtime(cfg, {"affinity_values": values})
    assert not consider(wary, "c2").accepted


def test_only_experienced_feedback_updates_the_credited_item():
    rt = init_runtime(setup()[0])
    choice = consider(rt, "c2")
    tick(rt, 0, RawEvent(type="food_given", t=0, item=choice.item, source="marta"))
    tick(rt, 1)
    assert rt.affinity("c2") == choice.score
    trace = tick(rt, 2, choice.outcome(2, -1))
    assert trace.affinity_experiences[0].entity == "c2"
    assert rt.affinity("c2") < choice.score
    assert choice.score == play([])["preview"]["score"]


def test_false_alarm_on_a_different_untried_cup_and_no_credit_after_refusal():
    assert play([], "c4")["preview"]["accept"]
    unseen = play([BAD, BAD], "c4")
    assert all(s["accept"] and s["item"] == "c2" for s in unseen["history"])
    assert not unseen["preview"]["accept"]
    assert play([BAD, BAD], "c1")["preview"]["accept"]
    assert play([BAD, BAD], "c5")["preview"]["accept"]
    with pytest.raises(ValueError, match="refusal"):
        play([BAD, BAD, {"item": "c4", "outcome": 1}])
    declined = play([BAD, BAD, {"item": "c4", "outcome": None}])
    assert not declined["history"][-1]["accept"]
    assert declined["history"][-1]["outcome"] is None
    # In the absence of an observation only elapsed time changes memory.
    other = play([BAD, BAD, {"item": "c2", "outcome": None}])
    assert declined["preview"] == other["preview"]
    assert report()["harmful"]["history"] == other["history"]


def test_explicit_and_unindexed_offers_preserve_engine_resolution():
    cfg = replace(setup()[0], affinities={"c2": -0.8})
    rt = init_runtime(cfg)
    explicit = consider(rt, "c2")
    assert (
        explicit.source == "exact" and explicit.score == -0.8 and not explicit.evidence
    )
    with pytest.raises(ValueError, match="declined"):
        explicit.outcome(1, 1)
    unknown = consider(rt, "unindexed")
    assert unknown.source == "neutral" and unknown.score == 0 and not unknown.accepted
    with pytest.raises(ValueError):
        consider(rt, "c1", alternative=float("nan"))
    with pytest.raises(ValueError):
        consider(rt, "c1").outcome(1, 1.1)


@pytest.mark.parametrize(
    "steps",
    [
        [{"item": "c2", "outcome": True}],
        [{"item": "c3", "outcome": 1}],
        [{"item": "other", "outcome": 1}],
        [BAD] * 21,
        [{}],
    ],
)
def test_replay_rejects_malformed_or_impossible_events(steps):
    with pytest.raises(ValueError):
        play(steps)
