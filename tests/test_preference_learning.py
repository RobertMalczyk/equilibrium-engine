"""Paired preference integration. No encoder or network calls required."""

import json
from dataclasses import replace

import numpy as np
import pytest

from engine.preference import learned_overlay
from eval.preference_live import replay
from eval.preference_pilot import REPORT, evaluate, margins, runtime
from experiment.fit_preferences import fit, fit_fields, fit_interactions, fit_shared
from experiment.preference_data import (
    FIT,
    HELD,
    KNOWN,
    VIEW_FIT,
    audit,
    read_split,
    traits,
)


@pytest.mark.parametrize("views", [False, True])
def test_disjoint_data_and_protected_profiles(views):
    audit(views=views)
    for split in ("train", "validation"):
        with pytest.raises(ValueError, match="held-out"):
            read_split(split, HELD, views)
    train, _, _ = read_split("train", KNOWN, views)
    assert len(train.vectors) == 96
    assert train.dimensions == 384


def test_custom_panel_needs_disjoint_splits_and_explicit_votes():
    training = read_split("train", KNOWN)
    valid, pairs, votes = read_split("validation", KNOWN)
    people = {name: traits(name) for name in KNOWN}
    with pytest.raises(ValueError, match="overlapping"):
        fit_fields(training, training, people, {})
    votes[0][0] = 0
    with pytest.raises(ValueError, match="signed votes"):
        fit_fields(training, (valid, pairs, votes), people, {})


def test_reverse_pair_keeps_both_models():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(6, 10))
    z = rng.normal(size=(4, 3))
    z -= z.mean(axis=0)
    y = rng.choice([-1, 1], (6, 4))
    shared = fit_shared(x, y, 0.1)
    slopes = fit_interactions(x, z, y, 0.1)
    x[2] *= -1
    y[2] *= -1
    np.testing.assert_allclose(fit_shared(x, y, 0.1), shared)
    np.testing.assert_allclose(fit_interactions(x, z, y, 0.1), slopes)
    np.testing.assert_allclose((slopes @ z.T).mean(axis=1), 0, atol=1e-12)


def test_wrong_geometry_or_missing_trait_rejected():
    raw, _, _ = read_split("train", KNOWN)
    views, _, _ = read_split("train", KNOWN, True)
    world, _, _ = read_split("test", HELD)
    model = json.loads(FIT.read_text(encoding="utf-8"))["personal"]
    with pytest.raises(ValueError, match="incompatible memory"):
        learned_overlay(views, world, model, model["mean"])
    with pytest.raises(ValueError, match="missing trait"):
        learned_overlay(raw, world, model, {})
    with pytest.raises(ValueError, match="incompatible encoder"):
        learned_overlay(raw, replace(world, revision="x"), model, model["mean"])


@pytest.mark.parametrize("views", [False, True])
def test_held_profiles_and_live_outcomes(views):
    for name in HELD:
        trial = replay(name, views)
        assert trial["selected"] in trial["offered"]
        assert trial["before"] == trial["unknown"]
        for key in [trial["selected"], *trial["untried"]]:
            assert trial["bad"][key] < trial["before"][key] < trial["good"][key]


@pytest.mark.slow
@pytest.mark.parametrize("views", [False, True])
def test_refit_without_test_inputs_and_check_engine_parity(monkeypatch, views):
    import experiment.fit_preferences as trainer

    def restrict(split, names, view):
        assert split in ("train", "validation") and tuple(names) == KNOWN
        return read_split(split, names, view)

    monkeypatch.setattr(trainer, "read_split", restrict)
    trained = fit(views)
    frozen = json.loads((VIEW_FIT if views else FIT).read_text(encoding="utf-8"))
    bank, _, _ = read_split("train", KNOWN, views)
    world, pairs, labels = read_split("validation", KNOWN, views)
    for mode in ("shared", "personal"):
        model = trained[mode]
        assert model["validation_brier"] == frozen[mode]["validation_brier"]
        predictions = []
        for name in KNOWN:
            rt = runtime(bank, world, model, name)
            other = runtime(bank, world, frozen[mode], name)
            actual = margins(rt, pairs)
            np.testing.assert_allclose(actual, margins(other, pairs), atol=1e-9)
            assert all(-1 <= v <= 1 for v in rt.affinity_values.values())
            assert rt.config.traits.keys() >= traits(name).keys()
            predictions.append(actual)
        error = np.mean((np.clip(np.asarray(predictions).T, -1, 1) - labels) ** 2) / 4
        assert error == pytest.approx(model["validation_brier"], abs=1e-9)


@pytest.mark.slow
@pytest.mark.parametrize(
    "split,views,file",
    [
        ("test", False, REPORT),
        ("transfer", False, REPORT.with_name("preference_transfer_original.json")),
        ("transfer", True, REPORT.with_name("preference_transfer_views.json")),
    ],
)
def test_reproduce_report(split, views, file):
    result = evaluate(split, views)
    assert result == json.loads(file.read_text(encoding="utf-8"))
    assert result["held"]["n"] == (40 if split == "test" else 48)
