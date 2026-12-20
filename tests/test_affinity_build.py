"""Offline compilation, closed vocabulary and the original geometry gate."""

import json
from pathlib import Path

import pytest
import yaml

from engine import affinity_field, filters
from engine.schema import RawEvent
from experiment import build_affinity

HERE = Path(build_affinity.__file__).parent
MANIFEST = HERE / "affinity_entities.yaml"
FIXTURE = HERE / "affect_fixture.json"


def test_offline_build_is_reproducible_and_matches_uncached_engine(tmp_path, capsys):
    output = tmp_path / "field.yaml"
    args = [str(MANIFEST), "--cache", str(FIXTURE), "--gate", "-o", str(output)]
    build_affinity.main(args)
    first = output.read_bytes()
    build_affinity.main(args)
    assert first == output.read_bytes()
    assert "PASS" in capsys.readouterr().err
    result = yaml.safe_load(first)
    assert result["affinities"] == {}
    raw = result["affinity_field"]
    field = affinity_field.build(raw)
    assert len(field.anchors) == 28
    assert filters.lookup("pebble", {}, field=field) == 0.0
    baseline = raw.pop("baseline")
    uncached = affinity_field.build(raw)
    assert len(baseline) == 72  # four explicitly neutral zero vectors
    for name in field.coordinates:
        assert baseline[name] == affinity_field.resolve(name, uncached)
        assert baseline[name] == filters.lookup(name, {}, field=field)
    # These are both held out of the shipped 28-anchor interpolation.
    assert baseline["wine_poisoned"] < 0 < baseline["wine_fine"]


def test_inline_beats_cache_and_only_hand_pins_override_the_blend():
    manifest = {
        "entities": [
            {"name": "food", "axes": [0, 0, 1, 0], "group": "anchor", "valence": 0.6},
            {"name": "soup", "valence": -0.5},
        ],
        "affinities": {"soup": 0.0},
    }
    cache = {"food": [1, 0, 0, 0], "soup": [0, 0, 1, 0]}
    fragment = build_affinity.compile_field(manifest, cache)
    raw = fragment["affinity_field"]
    assert raw["coordinates"]["food"] == [0, 0, 1, 0]
    assert raw["baseline"]["soup"] == 0.6
    field = affinity_field.build(raw)
    assert filters.lookup("soup", fragment["affinities"], field=field) == 0.0


def test_generated_cache_does_not_hide_later_learning():
    manifest = {
        "learning": {"half_life": 120, "rate": 0.25},
        "entities": [
            {"name": "food", "axes": [0, 0, 1, 0], "group": "anchor", "valence": 0.6},
            {"name": "stew", "axes": [0, 0, 1, 0]},
        ],
    }
    raw = build_affinity.compile_field(manifest, {})["affinity_field"]
    field = affinity_field.build(raw)
    start = affinity_field.initial_values(field)
    event = RawEvent("food_given", 0, item="stew", context={"affinity_experience": -1})
    learned = affinity_field.advance(
        field, start, affinity_field.experiences(field, {}, [event])
    )
    assert (
        affinity_field.resolve("stew", field, values=learned) < raw["baseline"]["stew"]
    )
    assert (
        affinity_field.resolve("stew", field, values=start) == raw["baseline"]["stew"]
    )


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        [1, 1],
        [0, 0, 0, 0],
        [1, 2, 0, 0],
        [0, 0, float("nan"), 0],
        [True, 0, 0, 0],
    ],
)
def test_unrated_or_invalid_entity_fails_closed(bad):
    with pytest.raises(ValueError, match="bread"):
        build_affinity.compile_field({"entities": [{"name": "bread", "axes": bad}]}, {})


def test_duplicate_name_fails_closed():
    row = {"name": "bread", "axes": [0, 0, 1, 0]}
    with pytest.raises(ValueError, match="duplicate"):
        build_affinity.compile_field({"entities": [row, row]}, {})


def test_bad_geometry_blocks_publication(tmp_path, capsys):
    original = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cache = tmp_path / "collapsed.json"
    cache.write_text(
        json.dumps(dict.fromkeys(original, [1, 0, 0, 0])), encoding="utf-8"
    )
    output = tmp_path / "field.yaml"
    output.write_text("unchanged", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        build_affinity.main(
            [str(MANIFEST), "--cache", str(cache), "--gate", "-o", str(output)]
        )
    assert exc.value.code == 2
    assert "geometry gate failed" in capsys.readouterr().err
    assert output.read_text(encoding="utf-8") == "unchanged"
