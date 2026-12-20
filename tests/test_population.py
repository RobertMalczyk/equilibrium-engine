"""Frozen population, sensory generalization, and real offer loop."""

import json
from dataclasses import replace

import numpy as np
import pytest

from engine.credit import on_contact, prefill
from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.simulation import tick
from eval.human_field import OUTPUT, load_world, populate, run
from experiment.human_data import INDEX, catalog, stimuli
from experiment.human_fit import MODEL, REPORT
from experiment.population import (
    condition,
    contextual,
    initial_scores,
    probes,
    sensory,
    split,
)
from experiment.unseen import OUTPUT as UNSEEN
from experiment.unseen import topic_fold


@pytest.fixture(scope="module")
def bank():
    return load_index(INDEX), json.loads(MODEL.read_text())


@pytest.fixture(scope="module")
def world():
    return load_world()


def test_no_cross_split_text_or_encoder_mismatch(bank):
    index, model = bank
    assert catalog()["objects"] == index.catalog["objects"]
    groups, cues = stimuli()
    assert [len(g) for g in groups.values()] == [48, 12, 16]
    assert len(set().union(*groups.values())) == 76
    assert len({s for row in cues for s in row}) == 60
    assert set(model["sensory"]["objects"]) == set(groups["train"])
    assert set(model["sensory"]["cues"]) == {s for row in cues for s in row[:4]}
    assert "changes" not in model["sensory"]
    with pytest.raises(ValueError):
        initial_scores(
            replace(index, revision="other"), model, "food", {}, ["cabbage"], []
        )


def test_separated_people_hidden_items_and_missing_values():
    a = np.arange(100 * 26, dtype=float).reshape(100, 26)
    a[:, 3] = np.nan
    train, valid, test = split(a)
    assert len(set(np.concatenate([train, valid, test])[:, 0])) == 100
    for n, subset in probes(test, 123).items():
        for shown, hidden, _ in subset:
            assert len(shown) == n
            assert not set(shown) & set(hidden)
            assert set(shown) | set(hidden) == set(range(26)) - {3}


def test_held_items_are_invisible_to_estimator():
    rng = np.random.default_rng(42)
    a = rng.uniform(-1, 1, (70, 23))
    x = rng.normal(size=(23, 20))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    hold = [0, 5, 8]
    ref = topic_fold(a[:50], a[50:], x, hold, 100)
    a[:50, hold] = np.nan
    check = topic_fold(a[:50], a[50:], x, hold, 100)
    for k in ref:
        np.testing.assert_array_equal(check[k], ref[k])


def test_rule_generalizes_and_has_no_rater_rows(bank):
    index, model = bank
    scores = json.loads(REPORT.read_text())
    for name, p in model["population"].items():
        assert set(p) == {"items", "mean", "covariance", "rank", "ridge", "temperature"}
        assert np.min(np.linalg.eigvalsh(p["covariance"])) >= -1e-10
        result = scores["population"][name]["test"]
        for n in ("5", "12"):
            for k in ("mean", "bias", "text"):
                assert result["latent"][n]["rmse"] < result[k][n]["rmse"]
    p = model["population"]["food"]
    v = [condition(p, {"beef steak": s})[1] for s in (-1, 0, 1)]
    assert v[0] < 0 < v[2] and v == sorted(v)
    for bad in (True, np.nan, 1.1):
        with pytest.raises(ValueError):
            condition(p, {"beef steak": bad})
    values, _ = initial_scores(index, model, "food", {}, p["items"], [])
    np.testing.assert_allclose(values, p["mean"])
    k = json.loads(UNSEEN.read_text())["food"]["kernel"]
    guessed, _ = initial_scores(
        index,
        model,
        "food",
        dict.fromkeys(p["items"][:5], 0.4),
        list(stimuli()[0]["test"]),
        [],
        kernel=k,
    )
    assert guessed.shape == (16,) and np.all(abs(guessed) <= 1)


def test_train_only_sensory_surface_reproduces_held_results(bank):
    index, model = bank
    groups, cues = stimuli()
    m, r = sensory(groups, cues, index)
    np.testing.assert_allclose(m["weights"], model["sensory"]["weights"], atol=1e-7)
    assert r["selected"] == "interaction"
    errors = r["models"]
    assert (
        errors["interaction"]["test"]
        < errors["additive"]["test"]
        < errors["cue"]["test"]
    )
    assert errors["interaction"]["correct"] < r["pairs"]
    items = list(groups["test"])
    new = [c[-1] for c in cues]
    pred = contextual(index, m, items, new)
    assert pred[1, 0] > 0 > pred[2, 0]
    assert pred[0, 8] < pred[0, 1] < 0
    assert pred[3, 7] < pred[3, 2]
    # Even corrupting all test labels cannot change the chosen matrix.
    groups["test"] = dict.fromkeys(items, [0.0] * len(cues))
    again, _ = sensory(groups, cues, index)
    np.testing.assert_allclose(again["weights"], m["weights"])


def test_prefill_is_not_exact_memory(world):
    cfg, _, _, views = world
    one = populate(world, {"beef steak": 1})
    other = populate(world, {"beef steak": -1})
    assert one.affinity_field.credit.prior != other.affinity_field.credit.prior
    assert one.affinity_field.anchors == cfg.affinity_field.anchors
    assert not set(views) & one.affinities.keys()
    key = next(iter(views))
    state = on_contact(init_runtime(one), key)
    assert not any(state.affinity_values.values())
    original = consider(state, key)
    assert original.score == original.prior and original.source == "learned"
    tick(state, 0, original.outcome(0, -1, impact=0.2, observation="specific"))
    assert consider(state, key).score == original.score
    assert any(state.affinity_pending.values())
    assert init_runtime(one).affinity(key) == original.score
    pinned = replace(one, affinities={key: -0.9})
    assert consider(init_runtime(pinned), key).score == -0.9


def test_bad_initial_surface_rejected(world):
    cfg, _, _, views = world
    for value in (float("nan"), -2, True):
        with pytest.raises(ValueError):
            prefill(cfg, dict.fromkeys(views, value))
    with pytest.raises(ValueError):
        prefill(cfg, {})


def test_five_hints_on_new_items(world):
    profile = dict.fromkeys(
        ["roast lamb", "beef steak", "bread", "rice", "carrot"], 0.5
    )
    cfg = populate(world, profile, project_new=True)
    npc = init_runtime(cfg)
    assert all(-1 <= npc.affinity(k) <= 1 for k in world[-1])
    assert all(v == 0 for v in npc.affinity_values.values())
    with pytest.raises(ValueError):
        populate(world, {}, project_new=True)


def test_two_counterfactuals_real_tick():
    recorded = json.loads(OUTPUT.read_text())
    observed = run()
    for a, b in zip(recorded["rows"], observed["rows"], strict=True):
        for key in ("before", "effect", "specific"):
            np.testing.assert_allclose(a[key], b[key], atol=1e-9)
    p = observed["rows"][0]
    assert p["before"][1] > 0 > p["specific"][1]
    assert p["before"][11] - p["effect"][11] > 0.2
    assert abs(p["before"][11] - p["specific"][11]) < 0.001
