import json
from collections import Counter
from dataclasses import replace

import pytest

from engine.atlas import TAU, load_atlas
from engine.credit import on_contact
from engine.offers import consider
from engine.simulation import tick
from eval.atlas import actor, experience, replay
from experiment.atlas_words import DATA


@pytest.fixture(scope="module")
def atlas():
    return load_atlas(DATA)


@pytest.fixture
def edda(atlas):
    return actor(atlas, "edda")


def test_lexical_coverage_and_context_variants(atlas):
    words = [r for r in atlas.rows.values() if "sense" in r]
    assert (
        len({r["sense"] for r in words})
        == len({r["label"] for r in words})
        == len(words)
    )
    assert Counter(r["group"] for r in words) == dict(
        act=1498, food=1050, role=700, look=492, place=888
    )
    assert len(atlas.rows) == len(words) + 143 + 50
    assert len(set(atlas.index.vectors.values())) == len(atlas.rows)


def test_human_holdout():
    data = json.loads((DATA / "evaluation.json").read_text())
    assert data["test"]["all"]["n"] >= 1000
    assert all(v["mae"] < v["baseline"] for v in data["test"].values())
    assert data["penalty"] == float(
        min(data["validation"], key=lambda k: data["validation"][k]["mae"])
    )


def test_cosines(atlas):
    import math

    for i, k in enumerate(atlas.rows):
        assert atlas.neighbors[k][k] == 1
        for other, w in atlas.neighbors[k].items():
            assert w == atlas.neighbors[other][k]
            if i % 100 == 0:
                assert 1 + TAU * math.log(w) == pytest.approx(
                    atlas.index.similarity(k, other), abs=1e-6
                )


def test_traits_and_prefill(atlas, edda):
    other = actor(atlas, "lutek")
    assert edda.affinity_values == {} and edda.affinity_pending == {}
    assert edda.affinity(atlas.key("dance")) != other.affinity(atlas.key("dance"))
    assert edda.affinity(atlas.key("wine")) == other.affinity(atlas.key("wine"))
    assert edda.affinity("inn/0/0") > 0 > edda.affinity("inn/0/9")
    assert edda.affinity("portrait/36") > 0 > edda.affinity("portrait/37")
    assert edda.affinity("unknown") == 0
    assert edda.affinity("cabbage_soup") == edda.config.affinities["cabbage_soup"]
    assert all(-1 <= edda.affinity(k) <= 1 for k in atlas.rows)


def test_first_offer_and_nearby_choice(atlas, edda):
    u, v = map(atlas.key, ("tavern", "pub"))
    offer = consider(edda, u)
    assert offer.accepted and offer.score == offer.prior and not offer.evidence
    trial = on_contact(edda, u)
    tick(trial, 0, offer.outcome(0, -1))
    assert consider(edda, v).accepted and not consider(trial, v).accepted
    assert v not in trial.affinity_values
    assert edda.affinity_values == {}
    assert trial.config.affinity_field.coordinates is atlas.index.vectors


def test_same_injury_different_unseen_decision(atlas, edda):
    source, target = map(atlas.key, ("tavern", "alehouse"))
    lutek = actor(atlas, "lutek")
    assert edda.affinity(target) == lutek.affinity(target) > 0
    for who, accepted in [(edda, False), (lutek, True)]:
        state = replay(who, source)
        assert target not in state.affinity_values
        assert consider(state, target).accepted is accepted


def test_outcome_requires_contact_and_one_view(atlas, edda):
    k = atlas.key("wine")
    with pytest.raises(ValueError, match="on_contact"):
        tick(edda, 0, experience(k))
    with pytest.raises(ValueError, match="single-view"):
        tick(
            on_contact(edda, k), 0, consider(edda, k).outcome(0, -1, observation="odor")
        )


def test_impact(atlas, edda):
    k = atlas.key("wine")
    before = edda.affinity(k)
    assert replay(edda, k, 1).affinity(k) > before > replay(edda, k).affinity(k)
    assert replay(edda, k, impact=0.2).affinity(k) == before
    assert replay(edda, k, impact=0.2, times=(0, 10, 20, 30)).affinity(k) == before
    assert replay(edda, k, impact=0.2, times=(0, 1, 2, 3)).affinity(k) < before


def test_appearance_is_not_a_relation(atlas, edda):
    before = edda.first_impression("stranger")
    trial = replay(edda, atlas.key("scar"))
    assert trial.affinity(atlas.key("scarf")) == edda.affinity(atlas.key("scarf"))
    assert trial.first_impression("stranger") == before
    quiet = actor(atlas, "edda")
    tick(quiet, 0)
    assert trial.relations == quiet.relations


def test_sparse_read_matches_full_explanation(atlas, edda):
    t = edda
    for i, name in enumerate(
        ["wine", "red wine", "bread", "dance", "tavern", "pub", "mask"]
    ):
        k = atlas.key(name)
        t = on_contact(t, k)
        tick(t, i, experience(k, i, 1 if i % 2 else -1))
    for k in list(atlas.rows)[::13] + list(t.affinity_values):
        offer = consider(t, k)
        assert offer.score == pytest.approx(
            max(-1, min(1, offer.prior + sum(e.contribution for e in offer.evidence)))
        )


def test_no_silent_replacement(atlas, edda):
    with pytest.raises(ValueError, match="free affinity"):
        atlas.bind(edda.config)
    with pytest.raises(ValueError):
        atlas.bind(replace(edda.config, affinity_field=None), gain=2)
