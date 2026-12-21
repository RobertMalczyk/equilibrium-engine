"""Independent checks for the fitted prior and the separation between read and write."""

import json
from dataclasses import replace

import numpy as np
import pytest

from engine.credit import on_contact
from engine.disposition import deform, personalize, project
from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.simulation import tick
from eval.layers import (
    CHOICE,
    MODES,
    OUTPUT,
    PROFILES,
    SCHEDULES,
    metrics,
    prepare,
    run,
)
from experiment.layer_fit import MODEL, REPORT, fit, sample
from experiment.layer_world import INDEX
from experiment.preference_data import traits


@pytest.fixture(scope="module")
def record():
    return json.loads(OUTPUT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def scene():
    return prepare()


def test_no_labels_from_held_people_in_slopes():
    rng = np.random.default_rng(942)
    x = rng.random((140, 2))
    y = np.clip(rng.normal(0, 0.1, (140, 4)) + x[:, 0:1] - 0.5, -1, 1)
    first, _, last = sample(np.arange(len(x)), y)
    assert not set(first[0]) & set(last[0])
    data = (["patience", "reactivity"], list("abcd"), x, y)
    m, r = fit(data)
    y[last[0]] *= -1
    other, s = fit(data)
    assert other == m
    assert s["test"]["traits"]["rmse"] > r["test"]["traits"]["rmse"]


def test_training_population_is_zero_and_gain_is_linear():
    models = json.loads(MODEL.read_text())
    for m in models.values():
        neutral = dict(zip(m["features"], m["center"], strict=True))
        assert list(deform(m, neutral).values()) == m["mean"]
        prior = deform(m, traits("lutek"), gain=0)
        np.testing.assert_array_equal(list(prior.values()), m["mean"])
        full = deform(m, traits("lutek"))
        half = deform(m, traits("lutek"), gain=0.5)
        for k in full:
            assert half[k] == pytest.approx((prior[k] + full[k]) / 2)
        assert any(abs(v - prior[k]) > 0.01 for k, v in full.items())
        for gain in (-1, True, float("nan"), 1.1):
            with pytest.raises(ValueError):
                deform(m, neutral, gain=gain)
        for key in m["features"]:
            bad = neutral | {key: float("inf")}
            with pytest.raises(ValueError):
                deform(m, bad)


def test_same_description_same_projection_and_no_person_name():
    m = json.loads(MODEL.read_text())["menu"]
    index = load_index(INDEX)
    a = m["items"][3]
    projected = project(m, index, {"first": a, "second": a})
    assert projected["slopes"] == [m["slopes"][3]] * 2
    assert deform(projected, traits("edda")) == deform(projected, traits("halgrim"))
    assert not set(PROFILES) & set(m["features"])


def test_empirical_counts_and_negative_controls():
    r = json.loads(REPORT.read_text())
    assert r["menu"]["responses"] == 1905 * 11 and r["drinks"]["responses"] == 389 * 9
    assert r["complete_drinks"]["responses"] == 371 * 9
    assert sum(r["interests"]["people"]) == 1010
    assert r["menu"]["ci95"]["mean"]["rmse_drop"][0] > 0
    assert r["menu"]["ci95"]["global"]["order_gain"][0] > 0
    assert r["drinks"]["ci95"]["mean"]["rmse_drop"][0] < 0
    assert r["interests"]["ci95"]["mean"]["rmse_drop"][0] < 0


def test_trait_change_is_new_baseline_not_memory(scene):
    rows, _, configs = scene
    a, b = [configs[n]["traits"] for n in ("lutek", "cichy")]
    with pytest.raises(ValueError):
        personalize(a, unchanged={})
    assert a.affinity_field.anchors == b.affinity_field.anchors
    ar, br = init_runtime(a), init_runtime(b)
    assert not any(ar.affinity_values.values()) and not any(br.affinity_values.values())
    assert not set(rows) & set(a.affinities)
    for k, r in rows.items():
        assert consider(ar, k).source == "learned"
        if r["group"] == "control":
            assert ar.affinity(k) == br.affinity(k) == r["base"]
    assert any(ar.affinity(k) != br.affinity(k) for k in rows)
    first = next(iter(rows))
    exact = init_runtime(replace(a, affinities={first: -0.72}))
    assert consider(exact, first).score == -0.72


def test_identical_experience_preserves_individual_differences(scene):
    rows, events, cfg = scene
    source, obs, _ = events[0]
    states = [
        on_contact(init_runtime(group["traits"]), source) for group in cfg.values()
    ]
    deltas = []
    for state in states:
        start = [state.affinity(k) for k in rows]
        result = consider(state, source, alternative=-1).outcome(0, -1, observation=obs)
        tick(state, 0, result)
        deltas.append(np.array([state.affinity(k) for k in rows]) - start)
        assert state.affinity_values == states[0].affinity_values
        saved = init_runtime(
            state.config,
            {
                "affinity_values": state.affinity_values,
                "affinity_pending": state.affinity_pending,
            },
        )
        assert all(saved.affinity(k) == state.affinity(k) for k in rows)
    for delta in deltas:
        np.testing.assert_allclose(delta, deltas[0], atol=1e-12)


def test_intervals_choices_and_width(record):
    before = record["before"]
    assert before["traits"] == before["width"]
    assert record["metrics"] == metrics(record["rows"], before, record["results"])
    assert record["metrics"]["start"]["population"]["divided"] == 0
    for s, body in record["results"].items():
        for m, frames in body["modes"].items():
            assert len(frames) == len(SCHEDULES[s])
            for f in frames:
                for n, row in f.items():
                    assert row["experienced"] == (s not in CHOICE or row["willing"])
                    if s in ("weak", "rare"):
                        assert row["scores"] == before[m][n]
    for n in PROFILES:

        def change(s):
            last = record["results"][s]["modes"]["traits"][-1][n]["scores"]
            return np.array(last) - np.array(before["traits"][n])

        # 24 ticks at dt=3 s span three 24-second half-lives.
        np.testing.assert_allclose(change("rest"), change("strong") / 8, atol=1e-12)
        assert change("strong").min() < change("frequent").min() < 0
        assert change("reward").max() > 0
    assert set(before) == set(MODES)


@pytest.mark.slow
def test_replay_all_schedules(record):
    assert json.loads(json.dumps(run())) == record
