"""Dual affinity uses existing kernel and update path, without vote-dependent features."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from engine.preference import learned_overlay
from engine.semantic import combine_views
from eval import dual_live, dual_pilot
from experiment.dual_data import (
    FIT,
    audit,
    field_panel,
    geometry,
    load_views,
    panel,
    subset,
)
from experiment.fit_dual import train
from experiment.fit_preferences import weights
from experiment.preference_data import HELD, KNOWN


@pytest.fixture(scope="module")
def views():
    return load_views()


def test_panel_sizes_and_no_held_training_votes():
    audit()
    for part, size in [("train", 92), ("validation", 16), ("fresh", 96)]:
        pairs, votes = panel(part, KNOWN)
        assert len(pairs) == len(votes) == size
        assert all(len(v) == 5 for v in votes)
        if part != "fresh":
            with pytest.raises(ValueError, match="held-out"):
                panel(part, HELD)


def test_combination_is_weighted_cosine_regardless_of_key_order(views):
    left, right = views["perception"], views["action"]
    assert combine_views(left, right, 1) is left
    assert combine_views(left, right, 0) is right
    right = replace(right, vectors=dict(reversed(right.vectors.items())))
    combo = combine_views(left, right, 0.25)
    assert combo.dimensions == 768
    assert all(math.isclose(math.hypot(*v), 1) for v in combo.vectors.values())
    for a, b in panel("fresh", ())[0]:
        assert combo.similarity(a, b) == pytest.approx(
            0.25 * left.similarity(a, b) + 0.75 * right.similarity(a, b)
        )


def test_incompatible_inputs_rejected(views):
    left, right = views["perception"], views["action"]
    for invalid in (-0.1, 1.1, float("nan"), True):
        with pytest.raises(ValueError):
            combine_views(left, right, invalid)
    with pytest.raises(ValueError, match="keys"):
        combine_views(left, views["raw"], 0.5)
    with pytest.raises(ValueError, match="encoder"):
        combine_views(left, replace(right, revision="v2"), 0.5)
    fit = json.loads(FIT.read_text(encoding="utf-8"))["combined"]
    good = geometry(views, "combined", fit["weight"])
    wrong = geometry(
        views, "combined", 1 - fit["weight"] if fit["weight"] != 0.5 else 0.25
    )
    with pytest.raises(ValueError, match="encoder"):
        learned_overlay(
            subset(good, good.catalog["memories"], "memories"),
            wrong,
            fit["personal"],
            fit["personal"]["mean"],
        )


def test_held_scores_match_engine_kernel(views):
    fit = json.loads(FIT.read_text(encoding="utf-8"))["combined"]
    model = fit["personal"]
    geometry_index = geometry(views, "combined", fit["weight"])
    bank, _, _ = field_panel(geometry_index, "train", KNOWN)
    fresh, pairs, _ = field_panel(geometry_index, "fresh", HELD)
    rt = dual_pilot.runtime(bank, subset(fresh, pairs[0], "objects"), model, HELD[0])
    basis = np.array([bank.vectors[a.name] for a in rt.config.affinity_field.anchors])
    kernel = weights(fresh, pairs[:1], basis, model["tau"])
    values = np.array(
        [rt.affinity_values[a.name] for a in rt.config.affinity_field.anchors]
    )
    expected = kernel[0] @ values
    np.testing.assert_allclose(expected, [rt.affinity(k) for k in pairs[0]], atol=1e-10)
    assert not set(fresh.vectors) & set(rt.affinity_values)


def test_live_replay_and_direction():
    result = dual_live.evaluate()
    assert result == json.loads(dual_live.REPORT.read_text(encoding="utf-8"))
    for mode in result.values():
        assert len(mode["runs"]) == 16
        for trial in mode["runs"]:
            before, bad, good = trial["scores"]["source"]
            assert bad < before < good


@pytest.mark.slow
def test_fit_reproduction_without_new_choices(monkeypatch):
    from experiment import fit_dual

    def guard(index, part, names):
        assert part in ("train", "validation") and tuple(names) == KNOWN
        return field_panel(index, part, names)

    monkeypatch.setattr(fit_dual, "field_panel", guard)
    fitted = train()
    original = json.loads(FIT.read_text(encoding="utf-8"))
    for method, model in fitted.items():
        assert model["selection"] == original[method]["selection"]
        assert model["weight"] == original[method]["weight"]
        for kind in ("shared", "personal"):
            for key, coeff in model[kind]["anchors"].items():
                saved = original[method][kind]["anchors"][key]
                assert saved["shared"] == pytest.approx(coeff["shared"], abs=1e-9)
                assert saved["slopes"] == pytest.approx(coeff["slopes"], abs=1e-9)


@pytest.mark.slow
def test_fresh_results_reproducible():
    scores = dual_pilot.evaluate()
    assert scores["held"]["n"] == 192 and scores["known"]["n"] == 480
    assert scores == json.loads(dual_pilot.REPORT.read_text(encoding="utf-8"))
