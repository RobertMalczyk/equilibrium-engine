"""Filter only the read path. Preserve the NPC's uncertainty and experience."""

import json
from dataclasses import replace

import pytest

from engine.credit import on_contact
from engine.offers import consider
from engine.runtime import init_runtime
from engine.selectivity import ReadFilter, context_support, omissions, overlaps
from engine.semantic import SemanticIndex
from engine.simulation import tick
from eval import selectivity_replication, selectivity_view
from eval.selectivity import REPORT, evaluate
from experiment.credit_fit import FIT as PREVIOUS
from experiment.credit_fit import configure, initial
from experiment.preference_data import HELD
from experiment.selectivity_data import (
    DEV,
    FIT,
    FRESH,
    MATCHED,
    OLD,
    REPLICATION,
    ROLES,
    audit,
    masked,
    records,
    world,
)
from experiment.selectivity_fit import select


def test_single_shared_word_requires_a_context_and_is_order_independent():
    texts = {
        "x": "the cracked bow of an old ship",
        "y": "a bow with a green string",
        "z": "the cracked bow of a second vessel",
        "a": "a copper plate",
    }

    def index(rows):
        return SemanticIndex(
            "toy", "1", 2, {"objects": rows}, {k: (1.0, 0.0) for k in rows}
        )

    visible = index(texts)
    omitted = {s for v in texts.values() for _, s in omissions(v)}
    masks = index(dict.fromkeys(omitted, "text"))
    assert ("x", "y", "the cracked of an old ship", "a with a green string") in set(
        overlaps(visible)
    )
    scores = context_support(visible, visible, masks)
    assert ("x", "0/z") not in scores and ("x", "1/a") not in scores
    assert scores["x", "0/y"] == scores["y", "0/x"] == 1.0
    rev = index(dict(reversed(list(texts.items()))))
    assert scores == context_support(rev, rev, masks)
    with pytest.raises(ValueError, match="encoder"):
        context_support(visible, visible, replace(masks, revision="2"))
    with pytest.raises(ValueError, match="missing"):
        context_support(visible, visible, index({}))


@pytest.mark.parametrize(
    "cutoff,width", [(1.1, 0), (0, -0.2), (None, 2), (float("nan"), 0)]
)
def test_bad_filter(cutoff, width):
    with pytest.raises(ValueError):
        ReadFilter({}, cutoff, width)


def test_distant_weak_reads_shrink_but_a_credible_mistake_can_survive():
    f = ReadFilter(
        {("coincidence", "0/a"): -0.2, ("decoy", "0/a"): 0.6}, cutoff=0.1, narrow=0.12
    )
    assert f.apply("coincidence", "0/a", 0.9) < 0.001
    assert f.apply("decoy", "0/a", 0.9) > 0.89
    assert f.apply("decoy", "1/b", 0.9) == 0.9
    for value in (0.0, 1e-250, 0.05, 0.3, 0.49, 0.5, 0.75, 1.0):
        assert 0 <= f.apply("other", "0/a", value) <= value
    assert f.apply("other", "0/a", 0.05) < 0.05


@pytest.mark.parametrize("replicate", [False, True])
def test_same_first_contact_real_tick_and_read_only_replay(replicate):
    data, landmarks = world(DEV)
    support = context_support(data.perception, data.action, masked(DEV, data))
    base = initial(data, HELD[:1])[HELD[0]]
    params = json.loads(PREVIOUS.read_text())["selected"]
    fit = json.loads(FIT.read_text())
    mode = (
        selectivity_replication.CONTEXT if replicate else fit["modes"][fit["selected"]]
    )
    tuned = ReadFilter(support, **mode)
    plain = configure(base, data, params, landmarks)
    active = configure(base, data, {**params, "read_filter": tuned}, landmarks)
    changed = 0
    for case in data.cases:
        states = [on_contact(init_runtime(cfg), case.source) for cfg in (plain, active)]
        assert states[0].freeze() == states[1].freeze()
        assert all(states[0].affinity(k) == states[1].affinity(k) for k in case.probes)
        for t in range(4):
            for rt in states:
                event = consider(rt, case.source, alternative=-1).outcome(
                    t, -1, impact=0.2, observation=case.observation
                )
                tick(rt, t, event)
            assert states[0].affinity_pending == states[1].affinity_pending
            assert states[0].affinity_values == states[1].affinity_values
        for key in case.probes:
            offer = consider(states[1], key)
            assert offer.score == pytest.approx(
                offer.prior + sum(x.contribution for x in offer.evidence)
            )
            assert offer.score >= states[0].affinity(key) - 1e-12
            changed += offer.score > states[0].affinity(key) + 0.001
    assert changed > 0


def test_data_boundaries_and_original_baselines():
    audit((*OLD, DEV, *FRESH, *REPLICATION, *MATCHED))
    result = json.loads(REPORT.read_text())
    assert result["rare_checks"] == 120
    for schedule, runs in result["results"].items():
        assert (
            runs["base"]["regression"]["paired"]
            == {"strong": 79, "frequent": 59}[schedule]
        )
        for mode, run in runs.items():
            assert len(run["rows"]) == 120
            if mode != "base":
                assert (
                    run["metrics"]["choose_echo"]
                    - runs["base"]["metrics"]["choose_echo"]
                    == run["paired"]["gained"] - run["paired"]["lost"]
                )


@pytest.mark.slow
def test_refit_and_frozen_evaluation():
    assert select() == json.loads(FIT.read_text())
    assert evaluate() == json.loads(REPORT.read_text())
    assert selectivity_replication.evaluate() == json.loads(
        selectivity_replication.REPORT.read_text()
    )
    assert selectivity_replication.evaluate(MATCHED) == json.loads(
        selectivity_replication.STRESS.read_text()
    )


def test_stress_panel_same_word_for_all_three_cues():
    for i, scene in enumerate(records("matched")):
        words = {k: set(dict(omissions(scene[k][i % 2]))) for k in ("source", *ROLES)}
        near, decoy, echo, far = (words["source"] & words[k] for k in ROLES)
        assert near == decoy == echo and len(near) == 1 and not far
    stress = json.loads(selectivity_replication.STRESS.read_text())
    assert stress["rare_checks"] == 40
    for modes in stress["results"].values():
        assert [modes["context"]["changes"][r]["eligible"] for r in ROLES] == [
            40,
            40,
            40,
            0,
        ]


def test_replication_counts_and_view(tmp_path):
    results = json.loads(selectivity_replication.REPORT.read_text())
    assert results["rare_checks"] == 120
    for role, counts in selectivity_replication.reviewers().items():
        assert sum(counts.values()) == 60
    for runs in results["results"].values():
        for role, counts in runs["context"]["changes"].items():
            assert counts["eligible_hits"] <= counts["eligible"] <= 120
            assert (
                runs["context"]["metrics"][role]["hits"]
                - runs["base"]["metrics"][role]["hits"]
                == counts["gained"] - counts["lost"]
            )
    out = tmp_path / "view.html"
    selectivity_view.build(out)
    html = out.read_text(encoding="utf-8")
    assert "/*DATA*/" not in html and "https://" not in html
    for name in (*FRESH, *REPLICATION, *MATCHED):
        assert all(f'"{name}/{i}"' in html for i in range(1, 21))
