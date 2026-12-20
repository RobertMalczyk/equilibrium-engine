# Building the object field offline

Run this from the source checkout. The command reads local files only. It needs PyYAML
and, for `--gate`, NumPy from the development dependencies.

```powershell
python -m experiment.build_affinity experiment/affinity_entities.yaml --cache experiment/affect_fixture.json --gate -o field.yaml
```

`field.yaml` contains the `affinity_field` and `affinities` sections for a persona.
Omit `-o` to print YAML. Checks go to stderr. Keep existing hand-written pins
when merging the fragment into a persona. An optional `learning` block in your
manifest is copied into `affinity_field`.

## Rate a game vocabulary

Save this example as `pantry.yaml` and run
`python -m experiment.build_affinity pantry.yaml -o pantry-field.yaml`.

```yaml
tau: 0.1
w0: 0.05
learning: {half_life: 120, rate: 0.25}
entities:
  - {name: hot_meal, group: anchor, valence: 0.6, axes: [0, 0, 0.8, 0.5]}
  - {name: spoiled_food, group: anchor, valence: -0.7, axes: [0.4, 1, 0, 0]}
  - {name: stew, axes: [0, 0, 0.9, 0.4]}
  - {name: cabbage_soup, axes: [0, 0, 0.8, 0.3]}
affinities:
  cabbage_soup: -0.3
```

Each row has a unique name. The four ratings, in order, describe threat, disgust,
care and delight on a scale from 0 to 1. Use inline `axes`, a JSON file such as the
original `experiment/.cache/affect_gpt-4o-mini.json` supplied with `--cache`, or both.
The cache format is `{"stew": [0, 0, 0.9, 0.4]}`. Inline ratings win. The builder
stops on missing ratings. Cache keys are names, so refresh ratings after changing
an object's meaning. The builder has no API client and does no text inference.

Only `group: anchor` rows supply a valence in [−1, 1]. Other labels are ignored
when building. The engine normalizes directions at load. For an explicitly
`group: neutral` row, four zeros mean no direction. The builder leaves that row
out of the geometry, so it gets the neutral fallback and cannot teach an anchor.
Other zero vectors fail validation. The defaults for `tau` and `w0` are 0.1 and 0.
Use a positive `w0` to reduce the influence of distant anchors.

The engine's own `build` and `resolve` compute each `affinity_field.baseline` entry
from the selected anchors. This keeps the static cache separate from explicit
`affinities`. In the example, stew can change as the field learns. The exact
cabbage soup preference stays at −0.3. Rebuild the baseline after editing coordinates,
anchor values or kernel parameters. See [live learning](live_affinity.md) for the
event format and the units of the example settings.

## What the optional gate measures

`experiment/affect_fixture.json` contains **new, illustrative hand ratings** for the
76 names in `experiment/affinity_entities.yaml`. The labels were visible when these
ratings were written. Use the fixture for regression tests only. It does not
reproduce the old model cache or establish accuracy on unseen content.

`--gate` requires ratings for those 76 names, even with a custom manifest.
It reuses the historical leave-one-out calculation, kernel grid, shuffled controls
and thresholds from `experiment/embed_geometry.py`. The check requires ≥70% sign
accuracy, ≥25% RMSE improvement over the shuffled control and ≤30% of the 22 pairs
with a sign error. A failed gate leaves the output untouched.

These are geometry checks. They use all other labeled rows for each prediction
and keep zero rows in the historical matrix. The example build uses just the 28
declared anchors and emits 72 coordinates plus four neutral fallbacks. The gate
does not tune gameplay parameters or evaluate learning during play.
