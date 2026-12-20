"""Only text chooses a position. Persona and gameplay determine the response there."""

import json
from dataclasses import replace

import pytest
import yaml

from engine.affinity_field import build, resolve
from engine.runtime import init_runtime
from engine.semantic import load_index
from engine.simulation import tick
from eval.affinity_demo import configs, meal, world
from experiment.build_semantic import DATA, MODEL, REVISION, compile_index


def profile():
    return yaml.safe_load((DATA / "inn.yaml").read_text(encoding="utf-8"))


def test_index_is_complete_before_the_first_event():
    index = world()
    assert index.model == MODEL and index.revision == REVISION
    assert index.catalog == yaml.safe_load(
        (DATA / "world.yaml").read_text(encoding="utf-8")
    )
    assert index.dimensions == 384
    assert (
        set(index.catalog["objects"])
        == yaml.safe_load((DATA / "labels_pl.yaml").read_text(encoding="utf-8")).keys()
    )
    assert index.neighbors("bruno", "people")[0][0] == "aleks"
    assert index.neighbors("stew")[0][0] == "soup"
    cfg, _, _ = configs()
    field = cfg.affinity_field
    assert (
        field.kernel_weights.keys()
        == field.baseline.keys()
        == index.catalog["objects"].keys()
    )
    assert set(field.coordinates).isdisjoint(x.name for x in field.anchors)
    assert "soup" not in cfg.affinities
    direct = replace(field, kernel_weights=None, baseline=None)
    rt = init_runtime(cfg)
    for item in field.coordinates:
        assert rt.affinity(item) == field.baseline[item] == resolve(item, direct)
    assert not rt.history_log


def test_profile_can_change_without_moving_any_point():
    original = configs()[0].affinity_field
    params = profile()
    for anchor in params["affinity_field"]["anchors"]:
        anchor["value"] *= -1
    other = build(world().overlay(params)["affinity_field"])
    assert original.coordinates == other.coordinates
    assert original.kernel_weights == other.kernel_weights
    assert resolve("stew", other) < 0 < resolve("stew", original)


def test_swapping_only_descriptions_transfers_the_effect_to_another_id(tmp_path):
    # Replay the encoder from the real text-to-vector cache, without a model dependency in CI.
    index = world()
    cached = {
        text: index.vectors[key]
        for group in index.catalog.values()
        for key, text in group.items()
    }
    objects = dict(index.catalog["objects"])
    objects["soup"], objects["bread"] = objects["bread"], objects["soup"]
    raw = compile_index(
        {**index.catalog, "objects": objects}, lambda texts: [cached[t] for t in texts]
    )
    path = tmp_path / "swapped.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    swapped = load_index(path)
    assert swapped.neighbors("stew")[0][0] == "bread"
    cfg, _, _ = configs()
    alt = build(swapped.overlay(profile())["affinity_field"], dt=cfg.dt)
    rt = init_runtime(replace(cfg, affinity_field=alt))
    tick(rt, 0, meal(0, "stew", -1))
    assert rt.affinity("bread") < 0 < rt.affinity("soup")
    assert swapped.neighbors("stew")[0][0] == "bread"


def test_reject_manual_coordinates_and_mixed_caches(tmp_path):
    params = profile()
    params["affinity_field"]["anchors"][0]["coord"] = [1, 0]
    with pytest.raises(ValueError, match="indexed memory"):
        world().overlay(params)
    with pytest.raises(ValueError, match="description"):
        compile_index({"objects": {"id": [1, 0]}}, None)
    raw = json.loads((DATA / "world.minilm.json").read_text(encoding="utf-8"))
    for v in ([1, 0], [0] * 384, [float("nan")] * 384):
        raw["vectors"]["soup"] = v
        path = tmp_path / "invalid.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        with pytest.raises(ValueError):
            load_index(path)
