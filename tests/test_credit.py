"""Behavior, persistence and data boundaries of selective live learning."""

import json
from dataclasses import replace

import pytest

from engine.credit import on_contact
from engine.offers import consider
from engine.runtime import init_runtime
from engine.simulation import tick
from eval import credit_contact, credit_limits, credit_view
from eval.credit_live import REPORT, TARGETS, evaluate, summarize
from experiment.credit_data import FOLLOWUPS, TEST, catalog, indirect, panel
from experiment.credit_fit import FIT, configure, initial, run, select
from experiment.dual_data import load_views
from experiment.preference_data import KNOWN, cue_id


@pytest.fixture(scope="module")
def setup():
    data = panel()
    cfg = initial(data, KNOWN[:1])[KNOWN[0]]
    params = json.loads(FIT.read_text())["selected"]
    return data, cfg, params


def test_identical_priors_and_no_exact_probe_or_recycled_description(setup):
    data, cfg, params = setup
    original = init_runtime(cfg)
    layered = init_runtime(configure(cfg, data, params))
    for k in data.perception.vectors:
        assert original.affinity(k) == layered.affinity(k)
    cases, texts, _ = catalog(("dev", *TEST, *FOLLOWUPS))
    assert len(cases) == 80 and len(texts) == 800
    anchors = {c.source for c in cases}
    assert not anchors.intersection(p for c in cases for p in c.probes)
    assert not {p for c in cases for p in c.probes}.intersection(cfg.affinities)
    for view in load_views().values():
        assert not {cue_id(s) for s in view.catalog["memories"].values()} & texts.keys()
    assert not indirect()[0].vectors.keys() & texts.keys()


def test_single_contact_no_peeking_and_scored_explanation(setup):
    data, cfg, params = setup
    a, b = data.cases[:2]
    base = init_runtime(configure(cfg, data, params, (b.source,)))
    rt = on_contact(base, a.source)
    assert on_contact(rt, a.source) is rt
    assert rt.config.affinity_field.credit.landmarks == (b.source, a.source)
    assert len(base.affinity_values) == 2
    for k in data.perception.vectors:
        assert rt.affinity(k) == base.affinity(k)
    source = consider(rt, a.source, alternative=-1)
    assert source.accepted
    untouched = rt.freeze()
    with pytest.raises(ValueError, match="observation"):
        tick(rt, 0, source.outcome(0, -1, observation="missing"))
    assert rt.freeze() == untouched
    with pytest.raises(ValueError, match="indexed"):
        on_contact(rt, "not-in-world")
    result = source.outcome(0, -1, observation=a.observations[0])
    tick(rt, 0, result)
    new = consider(rt, a.probes[0])
    assert new.score < new.prior
    assert new.prior == base.affinity(a.probes[0])
    assert new.score == pytest.approx(
        new.prior + sum(e.contribution for e in new.evidence)
    )
    assert base.history_log == [] and not any(base.affinity_values.values())
    assert base.affinity(a.probes[0]) > rt.affinity(a.probes[0])
    assert abs(base.affinity(a.probes[2]) - rt.affinity(a.probes[2])) < 0.02


def test_rare_frequent_and_replay_through_bank_growth(setup):
    data, cfg, params = setup
    a, b, c = data.cases[:3]
    first = configure(cfg, data, params, (b.source,))
    rt = on_contact(init_runtime(first), a.source)
    before = rt.affinity(a.probes[0])
    for schedule in ("quiet", "weak", "rare", "frequent", "strong", "good"):
        after = run(rt.config, a.source, a.observations[0], schedule)
        value = after.affinity(a.probes[0])
        if schedule in ("quiet", "weak", "rare"):
            assert value == before
        elif schedule == "good":
            assert value > before
        else:
            assert value < before
    offer = consider(rt, a.source, alternative=-1)

    def weak(t):
        return offer.outcome(t, -1, impact=0.2, observation=a.observations[0])

    tick(
        rt,
        0,
        consider(rt, b.source, alternative=-1).outcome(
            0, -1, observation=b.observations[0]
        ),
    )
    tick(rt, 1, weak(1))
    tick(rt, 2, weak(2))
    grown = on_contact(rt, c.source)
    assert any(grown.affinity_values.values()) and any(grown.affinity_pending.values())
    assert rt.history_log == grown.history_log
    assert rt.global_state == grown.global_state
    for key in data.perception.vectors:
        assert rt.affinity(key) == grown.affinity(key)
    save = json.loads(
        json.dumps(
            {
                "affinity_values": grown.affinity_values,
                "affinity_pending": grown.affinity_pending,
                "landmarks": grown.config.affinity_field.credit.landmarks,
            }
        )
    )
    rebuilt = configure(cfg, data, params, tuple(save.pop("landmarks")))
    restored = init_runtime(rebuilt, save)
    assert (
        rebuilt.affinity_field.kernel_weights
        == grown.config.affinity_field.kernel_weights
    )
    for t in (3, 4):
        for state in (restored, grown):
            tick(state, t, weak(t))
        assert restored.affinity_pending == grown.affinity_pending
        assert restored.affinity_values == grown.affinity_values
    assert grown.affinity(a.probes[0]) < rt.affinity(a.probes[0])


def test_identical_cues_under_different_ids_share_the_pending_trace(setup):
    data, _, params = setup
    case = data.cases[0]

    def alias(index):
        return replace(
            index,
            catalog={
                "objects": {
                    **index.catalog["objects"],
                    "alias": index.catalog["objects"][case.source],
                }
            },
            vectors={**index.vectors, "alias": index.vectors[case.source]},
        )

    two = replace(data, perception=alias(data.perception), action=alias(data.action))
    cfg = initial(two, KNOWN[:1])[KNOWN[0]]
    rt = init_runtime(configure(cfg, two, params, (case.source,)))
    assert on_contact(rt, "alias") is rt
    prefilled = configure(cfg, two, params, (case.source, "alias"))
    assert prefilled.affinity_field.credit.landmarks == (case.source,)
    for t, key in enumerate((case.source, "alias") * 2):
        event = consider(rt, key, alternative=-1).outcome(
            t, -1, impact=0.2, observation=case.observations[0]
        )
        tick(rt, t, event)
    assert (
        rt.affinity_values
        == run(rt.config, case.source, case.observations[0], "frequent").affinity_values
    )
    assert any(rt.affinity_values.values())


def test_same_terms_across_four_different_goods_share_one_trace(setup):
    data, _, params = setup
    case = data.cases[0]
    goods = tuple(c.source for c in data.cases[:4])
    # Keep four physical descriptions. Use the same verbal purchase agreement
    # and later overcharge for each. The new timber negotiation is only a query.
    action = data.action
    shared = replace(
        action,
        catalog={
            "objects": {
                **action.catalog["objects"],
                **dict.fromkeys(goods, action.catalog["objects"][case.source]),
            }
        },
        vectors={**action.vectors, **dict.fromkeys(goods, action.vectors[case.source])},
    )
    market = replace(data, action=shared)
    cfg = initial(market, KNOWN[:1])[KNOWN[0]]
    first = configure(cfg, market, params, (goods[0],))
    for preloaded in (False, True):
        state = init_runtime(
            configure(cfg, market, params, goods) if preloaded else first
        )
        query = case.probes[1]
        before = state.affinity(query)
        for t, key in enumerate(goods):
            previous = state.affinity(query)
            state = on_contact(state, key)
            assert state.affinity(query) == previous
            result = consider(state, key, alternative=-1).outcome(
                t, -1, impact=0.2, observation=case.observations[1]
            )
            tick(state, t, result)
            if t < 2:
                assert state.affinity(query) == before
            else:
                assert state.affinity(query) < before - 0.02
        assert len(state.affinity_values) == 5
        assert state.affinity(query) == pytest.approx(
            run(first, goods[0], case.observations[1], "frequent").affinity(query)
        )
        assert (
            abs(
                state.affinity(case.probes[2])
                - init_runtime(first).affinity(case.probes[2])
            )
            < 0.02
        )


def test_pins_cannot_be_learned_and_invalid_views_rejected(setup):
    data, cfg, params = setup
    a, b = data.cases[:2]
    cfg = replace(cfg, affinities={a.source: 0.91})
    rt = init_runtime(configure(cfg, data, params, (b.source,)))
    assert on_contact(rt, a.source) is rt
    tick(rt, 0, consider(rt, a.source).outcome(0, -1, observation=a.observations[0]))
    assert rt.affinity(a.source) == 0.91 and not any(rt.affinity_values.values())
    bad = replace(data, observations=replace(data.observations, revision="wrong"))
    with pytest.raises(ValueError, match="encoder"):
        configure(cfg, bad, params)
    with pytest.raises(ValueError, match="landmarks"):
        configure(cfg, data, params, (a.source, a.source))


def test_frozen_goals_and_negative_controls():
    report = json.loads(REPORT.read_text())
    for schedule in TARGETS:
        for mode, runs in report["runs"].items():
            stats = summarize(runs[schedule], schedule)
            assert stats == report["scores"][mode][schedule]
            if mode == "observed":
                assert all(stats["passes"].values())
            elif mode in ("exact", "legacy", "unobserved"):
                assert stats["paired"] == 0


def test_offline_view_contains_every_new_scene_and_no_external_dependency(tmp_path):
    dest = tmp_path / "view.html"
    credit_view.build(dest)
    html = dest.read_text(encoding="utf-8")
    assert "/*DATA*/" not in html and "https://" not in html
    for group in (*TEST, *FOLLOWUPS):
        assert all(f'"{group}/{i}"' in html for i in range(1, 17))


@pytest.mark.slow
def test_reproducible_fit_and_full_replay():
    assert select() == json.loads(FIT.read_text())
    assert evaluate() == json.loads(REPORT.read_text())


@pytest.mark.slow
def test_replay_first_contact_and_sequence():
    frozen = json.loads(credit_contact.REPORT.read_text())
    limits = json.loads(credit_limits.REPORT.read_text())
    for name in (*FOLLOWUPS, "test"):
        assert credit_contact.evaluate(name) == frozen[name]
        assert credit_limits.evaluate(name) == limits[name]
