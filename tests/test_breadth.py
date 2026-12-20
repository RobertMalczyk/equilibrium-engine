"""Causal controls for the optional influence of traits on negative transfer."""

import json
from dataclasses import replace

import pytest

from engine.affinity_field import shares
from engine.breadth import shifts, with_breadth
from engine.credit import on_contact
from engine.offers import consider
from engine.runtime import init_runtime
from engine.selectivity import ReadFilter, context_support
from engine.simulation import tick
from eval.breadth import NEW, PAST, PROFILES, REPORT, SCHEDULES, profiles, simulate
from eval.breadth_sequence import RULES, SEQUENCE, episode
from eval.breadth_summary import SUMMARY, outcomes, summary
from eval.breadth_view import build
from eval.selectivity_replication import CONTEXT
from experiment.credit_fit import FIT, configure, initial, run
from experiment.preference_data import traits
from experiment.selectivity_data import OLD, audit, masked, world


@pytest.fixture(scope="module")
def setup():
    data, seeds = world(NEW)
    base = initial(data, ("branic",))["branic"]
    params = json.loads(FIT.read_text())["selected"]
    params["read_filter"] = ReadFilter(
        context_support(data.perception, data.action, masked(NEW, data)), **CONTEXT
    )
    return configure(base, data, params, seeds), data.cases


def test_each_trait_changes_only_its_intended_view():
    middle = {key: 0.5 for key in traits("branic")}
    assert shifts(middle, scale=0.05) == (0, 0)
    for trait in middle:
        actual = shifts(dict(middle, **{trait: 1}), scale=0.05)
        target = {
            "threat_sensitivity": (0.05, 0.05),
            "novelty_seeking": (-0.025, 0),
            "reactivity": (0, 0.025),
        }
        assert actual == target.get(trait, (0, 0))
    assert shifts(traits("branic"), scale=0.05, separate=False) == shifts(
        traits("halgrim"), scale=0.05, separate=False
    )
    assert (
        shifts(traits("branic"), scale=0.05)[0]
        < 0
        < shifts(traits("branic"), scale=0.05)[1]
    )


@pytest.mark.parametrize("scale", [-1, 2, float("nan"), True])
def test_bad_breadth_rejected(setup, scale):
    cfg, _ = setup
    with pytest.raises(ValueError):
        with_breadth(cfg, scale=scale)


def test_same_start_writes_and_trace_after_first_contact(setup):
    cfg, cases = setup
    case = cases[0]
    assert with_breadth(with_breadth(cfg, scale=0.05), scale=0) == cfg
    a, b = [
        on_contact(init_runtime(c), case.source)
        for c in (cfg, with_breadth(cfg, scale=0.05))
    ]
    keys = (case.source, *case.probes)
    assert [a.affinity(k) for k in keys] == [b.affinity(k) for k in keys]
    assert shares(case.source, a.config.affinity_field) == shares(
        case.source, b.config.affinity_field
    )
    for t in range(4):
        for state in (a, b):
            outcome = consider(state, case.source, alternative=-1).outcome(
                t, -1, impact=0.2, observation=case.observation
            )
            tick(state, t, outcome)
        assert a.affinity_values == b.affinity_values
        assert a.affinity_pending == b.affinity_pending
        if t < 2:
            assert [a.affinity(k) for k in keys] == [b.affinity(k) for k in keys]
    assert any(abs(a.affinity(k) - b.affinity(k)) > 1e-8 for k in case.probes)
    rebuilt = init_runtime(
        b.config,
        {"affinity_values": b.affinity_values, "affinity_pending": b.affinity_pending},
    )
    for k in keys:
        offer = consider(b, k)
        assert offer == consider(rebuilt, k)
        assert offer.score == pytest.approx(
            offer.prior + sum(x.contribution for x in offer.evidence)
        )


def test_positive_silence_rare_and_exact_are_not_personalized(setup):
    cfg, cases = setup
    for case in cases[:2]:
        base = on_contact(init_runtime(cfg), case.source).config
        modified = with_breadth(base, scale=0.1)
        for schedule in ("quiet", "good", "weak", "rare"):
            before, after = [
                run(c, case.source, case.observation, schedule)
                for c in (base, modified)
            ]
            assert after.affinity_values == before.affinity_values
            for k in (case.source, *case.probes):
                assert after.affinity(k) == before.affinity(k)
                if schedule != "good":
                    assert after.affinity(k) == init_runtime(base).affinity(k)
        pinned = replace(modified, affinities={case.probes[0]: 0.81})
        assert (
            run(pinned, case.source, case.observation, "strong").affinity(
                case.probes[0]
            )
            == 0.81
        )


def test_distinct_traits_swap_the_order_only_for_the_split_rule(setup):
    cfg, cases = setup
    # Hold the exposure, prior and learned values still. Change only the traits
    # used by the breadth rule. No differences before the outcome or under threat alone.
    orders = set()
    for case in cases:
        state = on_contact(init_runtime(cfg), case.source)
        a, b = [replace(state.config, traits=traits(n)) for n in ("branic", "halgrim")]
        assert (
            with_breadth(a, scale=0.05, separate=False).affinity_field
            == with_breadth(b, scale=0.05, separate=False).affinity_field
        )
        x, y = [
            run(with_breadth(c, scale=0.05), case.source, case.observation, "strong")
            for c in (a, b)
        ]
        assert x.affinity_values == y.affinity_values
        for key in case.probes[:2]:
            if abs(x.affinity(key) - y.affinity(key)) > 1e-5:
                orders.add(x.affinity(key) > y.affinity(key))
    assert orders == {True, False}


def test_precommitted_decision_criterion_and_reproduction():
    audit((*OLD, *PAST, NEW))
    rows = json.loads(REPORT.read_text())["rows"]
    assert len(rows) == 180 and len({r["case"] for r in rows}) == 180
    stats = summary(rows)
    assert stats == json.loads(SUMMARY.read_text())
    for s in SCHEDULES:
        modes = stats["all"]["shared"][s]["modes"]
        assert not modes["fixed"]["disagreements"]
        assert not modes["threat"]["crossings"]
        for role in ("near", "ambiguous"):
            assert modes["split"]["counts"][role]["disagreements"] > 0
        assert modes["split"]["opposites"]
        assert "branic/halgrim" in modes["split"]["crossings"]
        assert all(stats["all"]["personal"][s]["within_limits"].values())
        diag = stats["all"]["shared"][s]["diagnostics"]
        at_zero = diag["alternative"]["0"]
        assert at_zero["divided"] == modes["split"]["distinct_scenes"]
        assert at_zero["eligible_scenes"] == modes["split"]["eligible_scenes"]
        assert at_zero["both_eligible"] == modes["split"]["both_eligible"]
        assert at_zero["divided"] == modes["split"]["changed_scenes"]
        assert at_zero["opposite"] == len(modes["split"]["opposites"])
        assert 0 < at_zero["margin_over_0.01"] <= at_zero["divided"]
        for side in diag["drop_at_least_0.05"].values():
            for role, fixed in side["fixed"]["lutek"].items():
                assert side["split"]["lutek"][role] <= fixed
                assert side["split"]["cichy"][role] >= fixed
        for row in rows:
            assert len({tuple(v) for v in row[s]["shared"]["fixed"]}) == 1
            assert len(row["personal"]) == len(PROFILES)


@pytest.mark.slow
def test_replay_unseen_border():
    expected = [
        r
        for r in json.loads(REPORT.read_text())["rows"]
        if r["case"].startswith(NEW + "/")
    ]
    assert list(simulate(NEW)) == expected


def test_offline_view_contains_the_same_180_scenes(tmp_path):
    dest = tmp_path / "out" / "report.html"
    build(dest)
    html = dest.read_text(encoding="utf-8")
    data, _ = json.JSONDecoder().raw_decode(html.split("const data=", 1)[1])
    assert data["rows"] == json.loads(REPORT.read_text())["rows"]
    assert data["sequences"] == {
        k: panel["rows"] for k, panel in json.loads(SEQUENCE.read_text()).items()
    }
    assert list(data["stories"]) == [r["case"] for r in data["rows"]]
    assert data["traits"] == {n: traits(n) for n in PROFILES}
    assert "/*DATA*/" not in html and "<script src" not in html


def test_sequence_keeps_initial_eligibility_and_order():
    panels = json.loads(SEQUENCE.read_text())
    starts = {
        r["case"]: r
        for r in json.loads(REPORT.read_text())["rows"]
        if r["case"].startswith(NEW + "/")
    }
    for order in ("forward", "reverse"):
        expected = list(starts) if order == "forward" else list(reversed(starts))
        for spacing in (1, 10):
            panel = panels[f"{order}/{spacing}"]
            rows = panel["rows"]
            assert [r["case"] for r in rows] == expected
            for scope in ("shared", "personal"):
                assert all(r[scope] == starts[r["case"]][scope] for r in rows)
                for mode in RULES:
                    assert panel["summary"][scope][mode] == outcomes(
                        rows, scope, "history", mode
                    )
            for row in rows:
                fixed = row["history"]["shared"]["fixed"]
                assert len({tuple(v) for v in fixed}) == 1


@pytest.mark.slow
def test_retained_field_through_twenty_different_harms():
    data, shared, personal = profiles(NEW)
    starts = {r["case"]: r for r in json.loads(REPORT.read_text())["rows"]}
    fresh = episode(data, shared, personal, starts, reverse=False, spacing=1)
    assert fresh == json.loads(SEQUENCE.read_text())["forward/1"]
