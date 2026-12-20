"""The fitted inn is an opt-in replay profile over the same world and memories."""

import json
import sys

import pytest

from eval import affinity_demo as demo


def test_fit_replaces_only_the_kernel_and_learning_parameters():
    fit = demo.ROOT / "experiment/trajectory_fit.json"
    model = json.loads(fit.read_text(encoding="utf-8"))["model"]
    learning = model["learning"]["field"]
    default = demo.configs()[0].affinity_field
    cfg, control, ticks = demo.configs(True)
    field = cfg.affinity_field
    assert field.tau == model["kernel"]["tau"]
    assert field.w0 == model["kernel"]["w0"]
    assert field.learning.rate == learning["rate"]
    assert field.learning.decay == pytest.approx(2 ** (-cfg.dt / learning["half_life"]))
    assert ticks == round(learning["half_life"] / cfg.dt)
    assert field.learning.outcomes == default.learning.outcomes
    assert field.anchors == default.anchors
    assert field.coordinates == default.coordinates
    assert control.affinity_field.baseline == field.baseline
    assert control.affinity_field.learning is None


def test_alternating_profiles_use_their_own_catalog_and_wait_duration():
    steps = [{"item": "stew", "outcome": -1}, {"item": "idle", "outcome": 0}]
    default = demo.play(steps)
    calibrated = demo.play(steps, calibrated=True)
    assert default == demo.play(steps)
    assert default["variant"] == "default"
    assert calibrated["variant"] == "calibrated"
    assert default["frames"] != calibrated["frames"]
    for data in (default, calibrated):
        cfg, _, ticks = demo.configs(data["variant"] == "calibrated")
        assert data["wait_seconds"] == ticks * cfg.dt
        start, meal, idle = (frame["values"]["stew"] for frame in data["frames"])
        point = next(p for p in data["field"]["points"] if p["id"] == "stew")
        assert point["start"] == start
        assert point["current"] == idle
        assert idle - start == pytest.approx(
            (meal - start) * cfg.affinity_field.learning.decay**ticks
        )


def test_calibrated_report_uses_the_same_replay_as_the_web_view(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["affinity_demo", "--calibrated", "--report"])
    demo.main()
    report = json.loads(capsys.readouterr().out)
    replay = demo.play(report["steps"], calibrated=True)
    for key in ("variant", "wait_seconds", "frames"):
        assert report[key] == replay[key]
