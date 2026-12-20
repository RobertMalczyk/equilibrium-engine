"""Exercise T1 with the real tick, including the state-dependent primary election."""

import math

import numpy as np
import pytest

from engine import stability
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona

HALF_LIFE = 30.0
RATE = 0.4
PRIOR = {"stew": 0.1, "bread": 0.3}
TAU, W0 = 0.1, 0.01
# Orthogonal unit coordinates give a closed-form independent credit calculation.
WEIGHTS = np.array([1.0, math.exp(-1 / TAU)])
WEIGHTS = WEIGHTS / (WEIGHTS.sum() + W0)


def _config(resolution=1.0, time_scale=1.0):
    return load_persona(
        "data/personas/lutek.yaml",
        "calibration/defaults.yaml",
        param_overrides={
            "tick": {"resolution_factor": resolution, "time_scale": time_scale},
            "affinity_field": {
                "tau": TAU,
                "w0": W0,
                "coordinates": {"stew": [1, 0], "bread": [0, 1]},
                "anchors": [{"name": k, "value": v} for k, v in PRIOR.items()],
                "learning": {"rate": RATE, "half_life": HALF_LIFE},
            },
        },
    )


def _meal(t=0, item="stew", outcome=-1.0, intensity=1.0, source="marta"):
    return RawEvent(
        t=t,
        type="food_given",
        item=item,
        source=source,
        intensity=intensity,
        context={"affinity_experience": outcome},
    )


def test_state_changes_the_primary_but_never_the_lessons():
    cfg = _config()
    events = [
        _meal(),
        _meal(item="bread", source="player", outcome=1.0),
        RawEvent(type="insult", t=0, source="player", intensity=0.25),
    ]
    a = init_runtime(cfg, {"relations": {"marta": {"resentment": 1.0}}})
    b = init_runtime(cfg, {"relations": {"player": {"resentment": 1.0}}})
    ta, tb = tick(a, 0, events), tick(b, 0, events)
    assert ta.event is events[0] and tb.event is events[1]
    assert ta.eff_inputs["insult"][0].value != tb.eff_inputs["insult"][0].value
    assert a.affinity_values == b.affinity_values
    assert a.affinity_values["stew"] < PRIOR["stew"]
    assert a.affinity_values["bread"] > PRIOR["bread"]


@pytest.mark.parametrize("resolution,time_scale", [(1, 1), (4, 1), (1, 80)])
def test_idle_half_life_in_game_seconds(resolution, time_scale):
    rt = init_runtime(_config(resolution, time_scale))
    rest = rt.affinity("stew")
    tick(rt, 0, _meal())
    displacement = rt.affinity("stew") - rest
    assert displacement < 0
    for t in range(1, round(HALF_LIFE * time_scale / rt.config.dt) + 1):
        tick(rt, t)
    assert rt.affinity("stew") - rest == pytest.approx(displacement / 2)


def test_measured_tick_jacobian_is_block_triangular():
    """Finite differences inside the unsaturated regime, before action post-effects."""
    cfg = _config()
    states = stability.LOOP_STATES
    n = len(states)
    event = _meal(intensity=0.25, outcome=-0.5)

    def step(point):
        rt = init_runtime(
            cfg,
            {
                "global_state": dict(zip(states, point[:n])),
                "affinity_values": dict(zip(PRIOR, point[n:])),
            },
        )
        committed = tick(rt, 0, event).state_after_commit.global_state
        return np.array(
            [committed[k] for k in states] + [rt.affinity_values[k] for k in PRIOR]
        )

    x = np.array([0.6] * n + list(PRIOR.values()))
    h = 1e-5
    jac = np.column_stack(
        [(step(x + d) - step(x - d)) / (2 * h) for d in h * np.eye(len(x))]
    )
    expected = stability.linearized_matrix(cfg.decay, cfg.couplings)
    np.testing.assert_allclose(jac[:n, :n], expected, atol=1e-9)
    # Memory influences frustration through the old preference. The reverse block is zero.
    gain = cfg.gains["frustration"]["preference_match"]
    np.testing.assert_allclose(
        jac[states.index("frustration"), n:], gain * WEIGHTS, atol=1e-9
    )
    assert not jac[n:, :n].any()
    decay = stability.decay_from(HALF_LIFE, cfg.dt)
    poles = decay * (1 - RATE * WEIGHTS * 0.25 * 0.5)
    np.testing.assert_allclose(jac[n:, n:], np.diag(poles), atol=1e-9)
    radius = max(abs(np.linalg.eigvals(jac)))
    assert radius < 1
    assert radius == pytest.approx(
        max(stability.spectral_radius(cfg.decay, cfg.couplings), *poles)
    )


@pytest.mark.parametrize("outcome", [-1.0, 1.0])
def test_full_tick_budget_converges_inside_bounds_without_saturation(outcome):
    rt = init_runtime(_config())
    credit = RATE * WEIGHTS[0]
    prior = PRIOR["stew"]
    # A simultaneous flood consumes the same budget as one full-strength event.
    tick(rt, 0, [_meal(outcome=outcome)] * 1024)
    assert rt.affinity_values["stew"] == pytest.approx(
        prior + credit * (outcome - prior)
    )

    # Sustained full input has an interior fixed point even in the unclipped equation.
    decay = stability.decay_from(HALF_LIFE, rt.config.dt)
    pole = (1 - credit) * decay
    bias = (1 - credit) * (1 - decay) * prior + credit * outcome
    limit = stability.steady_state_drift(pole, bias)
    assert -1 < limit < 1
    for t in range(1, 64):
        tick(rt, t, _meal(t, outcome=outcome))
    assert rt.affinity_values["stew"] == pytest.approx(limit)
