"""Audit held-out writers, unseen answers, and the published diary replay."""

import hashlib
import json
from dataclasses import replace
from math import comb

import pytest

from eval.diary_pilot import (
    MODELS,
    REPORT,
    evaluate,
    fit_writer,
    permuted_profiles,
    ranking,
    split,
    training_pool,
)
from experiment.diary_data import PREFIX, load
from experiment.diary_model import field, live_replay


def test_frozen_cues_and_temporal_split():
    diaries, index = load()
    assert len(diaries) == 6 and index.dimensions == 384
    cues = index.catalog["objects"]
    assert set(index.vectors) == set(cues) and len(cues) == 127
    for key, cue in cues.items():
        assert key == hashlib.sha256(cue.casefold().encode("utf-8")).hexdigest()[:16]
    ratings = choices = 0
    for name, rows in diaries.items():
        past, later = split(rows)
        assert len(past) == PREFIX == 5
        assert past == [r for r in rows if r.kind == "appraisal"][:5]
        assert all(r.day > past[-1].day for r in later)
        assert all(r.kind == "choice" for r in rows if r not in past + later)
        ratings += sum(r.kind == "appraisal" for r in later)
        choices += sum(r.kind == "choice" for r in later)
        train = training_pool(diaries, name)
        assert train.keys() == diaries.keys() - {name}
        for writer, values in train.items():
            assert values == {
                r.key: r.sign for r in diaries[writer] if r.kind == "appraisal"
            }
            assert set(values).isdisjoint(r.key for r in rows)
    assert (ratings, choices) == (68, 19)


def test_future_answers_and_all_decisions_cannot_change_fit():
    diaries, index = load()
    held = "evelyn"
    past, later = split(diaries[held])
    flipped = {
        name: [
            replace(r, sign=-r.sign)
            if r.kind == "choice" or (name == held and r in later)
            else r
            for r in rows
        ]
        for name, rows in diaries.items()
    }
    model, losses = fit_writer(index, diaries, held)
    other, altered_losses = fit_writer(index, flipped, held)
    assert losses == altered_losses
    assert {a.name for a in model.local.anchors} == {r.key for r in past}
    for r in later:
        assert model.predict(r.key) == other.predict(r.key)
        assert all(0 <= v <= 1 for v in model.predict(r.key).values())

    controls = list(permuted_profiles(index, model.shared, past))
    assert len(controls) == comb(PREFIX, sum(r.positive for r in past))
    assert len({c.local.anchors for c in controls}) == len(controls)
    assert model in controls
    for control in controls:
        assert control.personal_rate == model.personal_rate
        assert control.offset == pytest.approx(model.offset)


def test_live_replay_cannot_see_current_appraisal_or_any_choice():
    diaries, index = load()
    past, later = split(diaries["burney"])
    anchors = {r.key: r.sign for r in diaries["evelyn"] if r.kind == "appraisal"}
    shared = field(index, anchors, 0.25)
    original = live_replay(shared, past, later)
    flip_choices = [
        replace(r, sign=-r.sign) if r.kind == "choice" else r for r in later
    ]
    assert live_replay(shared, past, flip_choices) == original
    assert later[0].kind == "appraisal"
    edited = [replace(later[0], sign=-later[0].sign), *later[1:]]
    revised = live_replay(shared, past, edited)
    assert revised[later[0].key] == original[later[0].key]
    assert revised[later[1].key] != original[later[1].key]


def test_ranking_ties_one_sided_writers_and_equal_weighting():
    def row(sign, p):
        return {"sign": sign, "scores": dict.fromkeys(MODELS, p)}

    groups = {
        "A": [row(1, 0.8), row(-1, 0.8), row(-1, 0.6)],
        "B": [row(1, 0.2), row(-1, 0.3)],
        "C": [row(-1, 1.0)],
    }
    ranks = ranking(groups)
    assert set(ranks["by_writer"]) == {"A", "B"}
    assert ranks["by_writer"]["A"]["pairs"] == 2
    assert ranks["macro_auc"]["shared"] == 0.375
    assert ranking({"C": groups["C"]})["macro_auc"] == {}


@pytest.mark.slow
def test_reproduce_diary_report():
    result = evaluate()
    assert result == json.loads(REPORT.read_text(encoding="utf-8"))
    for kind in ("choice", "appraisal"):
        counts = result[kind]["pooled"]
        assert counts["models"]["shared"]["positive_predictions"] == counts["n"]
        assert counts["models"]["personal"]["negative_correct"] == 0
