"""Observed consequences steer the inn's reactive selector on later meals."""

from dataclasses import replace

import pytest

from engine.credit import with_credit
from engine.offers import consider
from engine.runtime import init_runtime
from engine.semantic import SemanticIndex
from engine.simulation import tick
from eval.affinity_demo import configs, meal


def _index(vectors):
    return SemanticIndex("toy", "1", 3, {"objects": {k: k for k in vectors}}, vectors)


@pytest.fixture(scope="module")
def inn():
    cfg = configs()[0]
    prior = cfg.affinity_field
    broth = (1.0, 0.0, 0.0)
    on_credit = (0.0, 1.0, 0.0)
    other = dict.fromkeys(prior.coordinates, (0.0, 0.0, 1.0))
    # Soup resembles the stew. Dumplings share its payment terms. Barley shares neither.
    field = with_credit(
        prior,
        _index(dict(other, stew=broth, soup=(0.96, 0.0, 0.28))),
        _index(dict(other, stew=on_credit, dumplings=(0.0, 0.96, 0.28))),
        _index({"taste": broth, "bill": on_credit}),
        ("stew",),
        threshold=0.0,
        temperature=0.05,
        neutral_cosine=0.5,
    )
    return replace(cfg, affinity_field=field)


@pytest.mark.parametrize(
    "item, after_taste, after_bill",
    [
        ("soup", "neutral", "positive_response"),
        ("dumplings", "positive_response", "neutral"),
        ("barley", "positive_response", "positive_response"),
    ],
)
def test_observation_selects_which_new_meal_loses_the_positive_response(
    inn, item, after_taste, after_bill
):
    def response(signal, observation):
        rt = init_runtime(inn)
        original = rt.affinity(item)
        result = consider(rt, "stew").outcome(0, signal, observation=observation)
        tick(rt, 0, result)
        if item == "barley":
            assert abs(rt.affinity(item) - original) <= 0.02
        return tick(rt, 1, meal(1, item)).selection.action

    assert response(0, "taste") == "positive_response"
    assert response(-1, "taste") == after_taste
    assert response(-1, "bill") == after_bill


@pytest.mark.parametrize("signal, later", [(0, "neutral"), (1, "positive_response")])
def test_old_snapshot_then_recovery_after_a_good_meal(inn, signal, later):
    rt = init_runtime(inn)
    initial = rt.affinity("soup")
    # Both orders were accepted before either consequence arrived.
    first = consider(rt, "stew").outcome(0, -1, observation="taste")
    second = consider(rt, "stew").outcome(2, signal, observation="taste")

    same_tick = tick(rt, 0, [first, meal(0, "soup")])
    assert same_tick.eff_inputs["preference_match"][0].value == initial
    assert same_tick.selection.action == "positive_response"
    assert rt.affinity("soup") < 0 < initial
    assert tick(rt, 1, meal(1, "soup")).selection.action == "neutral"

    tick(rt, 2, second)
    assert tick(rt, 3, meal(3, "soup")).selection.action == later
