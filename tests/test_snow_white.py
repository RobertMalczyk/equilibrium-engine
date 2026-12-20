"""Audit literary replay without invoking a language model."""

import json
from copy import deepcopy

import pytest
import yaml

from engine.offers import consider
from eval.snow_white import (
    DATA,
    REPORT,
    evaluate,
    new_game,
    omit_at_read,
    read_protocol,
    replay,
    setup,
)


def test_frozen_cues_exclude_outcomes_names_and_direct_ratings():
    text = yaml.safe_load((DATA / "perceptions.yaml").read_text(encoding="utf-8"))
    index, _, _ = setup()
    assert index.catalog == text
    assert index.dimensions == 384
    protocol = read_protocol()
    memories = {**protocol["background"], **protocol["prior_events"]}
    assert memories.keys() == text["memories"].keys()
    assert set(text["objects"]) == {w + str(i) for w in "ab" for i in range(1, 8)}
    rt = new_game(memories, True)
    for k, s in text["objects"].items():
        assert not any(
            word in s.lower()
            for word in ("queen", "poison", "snow white", "accept", "refuse")
        )
        assert k not in memories and consider(rt, k).source == "learned"


def test_book_labels_are_not_model_inputs():
    protocol = read_protocol()
    flipped = deepcopy(protocol)
    for visit in flipped["visits"]:
        for d in visit["decisions"]:
            d.update(accepted=not d["accepted"], action="redacted")
    a, b = (replay(p, "a") for p in (protocol, flipped))
    assert a["correct"] + b["correct"] == 6
    for original, edited in zip(a["decisions"], b["decisions"], strict=True):
        assert original["book"] != edited["book"]
        assert original["score"] == edited["score"]
        assert original["strongest"] == edited["strongest"]


@pytest.mark.parametrize("visit, prefix", [(0, 1), (1, 3)])
def test_consequence_can_only_change_later_visits(visit, prefix):
    original = read_protocol()
    altered = deepcopy(original)
    altered["visits"][visit]["consequence"]["signal"] = 1
    a, b = (replay(p, "a")["decisions"] for p in (original, altered))
    assert a[:prefix] == b[:prefix]
    assert a[prefix:] != b[prefix:]
    assert replay(original, "a", learning=False) == replay(altered, "a", learning=False)


def test_tasting_is_compared_at_identical_memory():
    protocol = read_protocol()
    same = deepcopy(protocol)
    same["visits"][-1]["untasted"] = 6
    result = replay(same, "b")
    assert result["tasting_effect"] == 0
    assert result["decisions"] == replay(protocol, "b")["decisions"]


def test_removing_a_memory_at_read_does_not_change_the_state():
    prior = read_protocol()["prior_events"]
    rt = new_game(prior, True)
    original = rt.freeze()
    other = new_game({k: v for k, v in prior.items() if k != "m16"}, True)
    assert omit_at_read(rt, "a4", "m16") == pytest.approx(consider(other, "a4").score)
    assert rt.freeze() == original


def test_published_results_match_engine():
    report = evaluate()
    assert report == json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["count"] == 6
    assert report["always_accept"] == report["always_refuse"] == 3
    for run in report["runs"].values():
        assert run["main"]["decisions"][0] == run["static"]["decisions"][0]
        assert [d["book"] for d in run["main"]["decisions"]] == [
            True,
            False,
            True,
            False,
            False,
            True,
        ]
