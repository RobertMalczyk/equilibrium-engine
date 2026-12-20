"""Audit the frozen narratives without loading a text model or fitting a field."""

import json
from collections import defaultdict

import pytest

from engine.semantic import load_index
from experiment import trajectories as tr
from experiment.build_semantic import MODEL, REVISION
from experiment.story_oracle import reaction


@pytest.fixture(scope="module")
def corpus():
    scenes, challenge = tr.sources()
    rows = {s: list(tr.generate(s, scenes[s])) for s in tr.SEEDS}
    return scenes, challenge, tr.catalogs(scenes, challenge), rows


def test_splits_share_no_themes_text_ids_or_event_tapes(corpus):
    scenes, challenge, groups, rows = corpus
    assert set(scenes) == set(tr.SEEDS) == {"train", "validation", "test"}
    assert len(set(tr.SEEDS.values())) == len(scenes)
    themes = [s["theme"] for split in scenes.values() for s in split]
    themes.extend(story["id"] for story in challenge)
    assert len(set(themes)) == len(themes)
    seen, tapes = set(), set()
    for split, catalog in groups.items():
        for group in catalog.values():
            for key, text in group.items():
                assert key == tr.key(text) and key not in seen
                seen.add(key)
        if split == "challenge":
            events = {
                tuple((e["tick"], e["outcome"]) for e in story["events"])
                for story in challenge
            }
        else:
            events = {
                tuple((tick, x) for tick, _, x in row["events"]) for row in rows[split]
            }
        assert events and tapes.isdisjoint(events)
        tapes.update(events)


def test_only_descriptions_reach_the_embedding_index(corpus):
    scenes, challenge, groups, _ = corpus
    expected = {
        s[k]
        for split in scenes.values()
        for s in split
        for k in ("source", "near", "contrast", "memory", "other_memory")
    }
    for story in challenge:
        expected.update(story["objects"].values())
        expected.update(memory["text"] for memory in story["memories"])
    assert expected == {
        text
        for catalog in groups.values()
        for group in catalog.values()
        for text in group.values()
    }


def test_manifest_indexes_and_reproducible_histories(corpus):
    scenes, _, groups, rows = corpus
    manifest = json.loads((tr.DATA / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["seeds"] == tr.SEEDS
    assert manifest["roles"] == list(tr.ROLES)
    files = {"scenes.yaml", "challenge.yaml"}
    for split, catalog in groups.items():
        name = f"{split}.minilm.json"
        files.add(name)
        index = load_index(tr.DATA / name)
        assert (index.model, index.revision, index.dimensions) == (MODEL, REVISION, 384)
        assert index.catalog == catalog
    for split, histories in rows.items():
        name = f"{split}.jsonl"
        files.add(name)
        lines = (tr.DATA / name).read_text(encoding="utf-8").splitlines()
        assert (
            list(map(json.loads, lines))
            == histories
            == list(tr.generate(split, scenes[split]))
        )
    assert manifest["files"] == {name: tr.digest(tr.DATA / name) for name in files}


def test_histories_reference_local_items_and_observe_before_learning(corpus):
    _, _, groups, rows = corpus
    ids = set()
    control = tr.ROLES.index("far")
    for split, histories in rows.items():
        for row in histories:
            assert row["id"] not in ids
            ids.add(row["id"])
            assert len(set(row["items"])) == len(row["items"]) == len(tr.ROLES)
            assert set(row["items"]) <= groups[split]["objects"].keys()
            assert (
                row["anchors"]
                and row["anchors"].keys() <= groups[split]["memories"].keys()
            )
            assert all(-1 <= v <= 1 for v in row["anchors"].values())
            times = [t for t, _, _ in row["events"]]
            assert times == sorted(set(times))
            assert row["ticks"] == sorted(set(row["ticks"]))
            assert row["ticks"][0] == 0 <= times[0]
            assert row["ticks"][-1] > times[-1] + 1
            for t, item, x in row["events"]:
                assert item == row["items"][0] and 0 < abs(x) <= 1
                assert t + 1 in row["ticks"]
            initial = row["ratings"][0]
            for now, scores in zip(row["ticks"], row["ratings"], strict=True):
                assert len(scores) == len(tr.ROLES) and all(
                    -1 <= x <= 1 for x in scores
                )
                assert scores[control] == initial[control]
                # Reverse every as-yet unobservable outcome, including the current tick.
                changed = [(t, x if t < now else -x) for t, _, x in row["events"]]
                for role, base, label in zip(tr.ROLES, initial, scores, strict=True):
                    result = reaction(base, role, changed, now, row["temperament"])
                    assert round(result, 6) == label


def test_twins_share_a_start_and_reversals_change_only_order(corpus):
    for histories in corpus[-1].values():
        pairs = defaultdict(list)
        for row in histories:
            pairs[row["theme"], row["temperament"], row["script"]].append(row)
        assert any(script == "reversal" for _, _, script in pairs)
        for (_, _, script), (a, b) in pairs.items():
            for key in ("anchors", "items", "ticks"):
                assert a[key] == b[key]
            assert a["ratings"][0] == b["ratings"][0]
            assert a["events"] == [[t, item, -x] for t, item, x in b["events"]]
            if script == "reversal":
                assert [x for _, _, x in a["events"]] == [
                    x for _, _, x in reversed(b["events"])
                ]
                probe = a["ticks"].index(a["events"][-1][0] + 1)
                assert a["ratings"][probe][0] != b["ratings"][probe][0]
