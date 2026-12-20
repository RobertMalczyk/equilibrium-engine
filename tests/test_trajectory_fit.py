"""Separate model inputs, reference judgments and the withheld partitions."""

import json
import shutil
from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from engine.semantic import load_index
from eval.trajectory_benchmark import REPORT, evaluate, predictions, transfer
from experiment.fit_trajectories import FIT, Batch, checked, fit
from experiment.trajectories import DATA


def frozen():
    return json.loads(FIT.read_text(encoding="utf-8"))


def test_fit_reproduces_without_access_to_holdouts(tmp_path):
    # No scenes, challenge stories, test rows or vectors are available here.
    expected = frozen()
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    keep = {
        s + ext for s in ("train", "validation") for ext in (".jsonl", ".minilm.json")
    }
    assert set(expected["files"]) == keep
    manifest["files"] = {name: manifest["files"][name] for name in keep}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name in keep:
        shutil.copyfile(DATA / name, tmp_path / name)
    assert fit(tmp_path) == expected
    (tmp_path / "train.jsonl").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="changed since freeze"):
        Batch.read("train", tmp_path)


def test_predictions_do_not_consume_labels_audit_fields_or_future_evidence():
    model = frozen()["model"]
    index = load_index(checked("validation.minilm.json"))
    row = Batch.read("validation").rows[0]
    edited = deepcopy(row)
    for k in ("id", "theme", "script", "temperament"):
        del edited[k]
    edited["ratings"] = np.ones_like(row["ratings"])
    later = deepcopy(edited)
    last = later["events"][-1]
    last[2] *= -1
    outputs = predictions(Batch([row, edited, later], index), index, model)
    for scores in outputs.values():
        np.testing.assert_array_equal(scores[0], scores[1])
        np.testing.assert_array_equal(scores[0, :6], scores[2, :6])
    assert abs(outputs["field"][0, 6, 0] - outputs["field"][2, 6, 0]) > 0.01


def test_credit_depends_on_event_identity_and_text_not_query_column():
    model = frozen()["model"]
    index = load_index(checked("train.minilm.json"))
    row = Batch.read("train").rows[0]
    shuffled = deepcopy(row)
    shuffled["items"].reverse()
    shuffled["anchors"] = dict(reversed(shuffled["anchors"].items()))
    results = predictions(Batch([row, shuffled], index), index, model)
    for out in results.values():
        np.testing.assert_allclose(out[0], out[1, :, ::-1], atol=1e-12)
        np.testing.assert_allclose(out[:, 0], results["static"][:, 0], atol=1e-12)
    exact = results["exact"][0]
    np.testing.assert_allclose(exact[1:, 1:] - exact[0, 1:], 0, atol=1e-12)
    assert np.max(np.abs(exact[1:, 0] - exact[0, 0])) > 0.1


def test_transfer_conditions_on_reference_and_uses_strict_thresholds():
    row = {"items": ["a", "b", "c", "d"], "events": [], "anchors": {}}
    target = np.zeros((1, 5, 4))
    target[0, 1:, 1] = [0.2, -0.25, 0.25, 0.05]
    target[0, 2, 2] = 0.2
    predicted = np.zeros_like(target)
    predicted[0, 1:, 1] = [0.1, 0.125, 0.05, 0.35]
    predicted[0, 1:, 2] = [0.05, 0.35, 0, 0.3]
    predicted[0, 1:, 3] = [0, 0, -0.05, -0.2]
    batch = SimpleNamespace(rows=[row], targets=target)
    results = transfer(batch, {"trial": predicted, "offset": target + 0.5})
    assert results["probes"] == 4
    trial = results["models"]["trial"]
    assert trial["correct_direction"] == {"count": 1, "n": 3, "rate": 0.333333}
    assert trial["stronger_than_contrast"] == {"count": 2, "n": 3, "rate": 0.666667}
    assert trial["spurious"]["contrast"] == {"count": 1, "n": 3, "rate": 0.333333}
    assert trial["spurious"]["far"] == {"count": 1, "n": 4, "rate": 0.25}
    offset = results["models"]["offset"]
    assert offset["change_mae"] == 0 and offset["post_rating_mae"] == 0.5


@pytest.mark.parametrize("overlap", [{"events": [(1, "b", -1)]}, {"anchors": {"b": 0}}])
def test_transfer_rejects_near_item_seen_in_another_history(overlap):
    a = {"items": ["a", "b", "c", "d"], "events": [], "anchors": {}}
    b = {**a, "items": ["b", "e", "c", "d"], **overlap}
    with pytest.raises(ValueError, match="near item"):
        transfer(SimpleNamespace(rows=[a, b]), {})


@pytest.mark.slow
def test_saved_report_replays_through_game_ticks():
    report = evaluate()
    assert report == json.loads(REPORT.read_text(encoding="utf-8"))
    assert report["test"]["static"]["reversal_order"]["ties"] > 0
    assert report["challenge"]["unseen_directional"]["n"] > 0
    audit = report["transfer"]
    assert audit["unique_near"] == 8
    assert audit["near_with_outcome"] == audit["near_as_anchor"] == 0
    for mode, scores in audit["models"].items():
        assert scores["change_mae"] == report["test"][mode]["role"]["near"]
    assert audit["models"]["exact"]["correct_direction"]["count"] == 0
