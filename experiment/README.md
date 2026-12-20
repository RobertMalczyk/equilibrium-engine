# Affinity embedding-geometry gate

To compile a field from local ratings or rerun the gate without an API key,
see [Building the object field offline](../docs/affinity_build.md).

A cheap (~1–2h, fractions of a cent) **go/no-go** feasibility check to run **before** building any
affinity auto-fill pipeline. Full rationale: `docs/affinity_auto_fill_findings.md` §4.

**Question:** do off-the-shelf OpenAI text embeddings encode **affective** valence (like/dislike), or
only **topical** similarity? If topical, the field's kernel assigns credit to the wrong anchors and no
downstream calibration rescues it — so this gates everything.

## Files
- `affinity_entities.yaml` — 76 hand-labeled entities `(name, valence ∈ [−1,1], text, text_rich)`, incl.
  **22 adversarial pairs** (topically near, affectively opposite: snake / pet snake, wine / poisoned wine …).
- `embed_geometry.py` — builds coordinates from a chosen SOURCE, runs leave-one-out reconstruction with the
  **field's own blend** (`v̂=Σw·v/(Σw+w0)`, `w=exp((cos−1)/τ)`), sweeps `τ`/`w0`, computes metrics + a
  shuffled-coordinate null control, and prints a pre-registered GO/NO-GO.
- `RESULTS_{plain,rich,affect}.md` — generated reports (verdict, metrics table, adversarial-pair table).
- `.cache/` — cached coordinates (gitignored; reruns never re-hit the API).

## Coordinate sources (`--source`)
- **`embed`** (default) — OpenAI text embeddings of the entity text. `--variant plain` embeds the
  object-focused `text`; `--variant rich` embeds the affect/consequence-foregrounding `text_rich`.
- **`affect`** — an LLM (`gpt-4o-mini` by default) places each entity on four interpretable **appraisal
  axes** (threat, disgust, care, delight) from its description ONLY, never seeing the authored valence.
  Those axes ARE the coordinates. Deliberately no direct good/bad axis, so valence must EMERGE from the
  geometry via the anchor blend — a genuine test of whether an affect-structured space generalizes.

## Run
```
# key: paste into ./.env at the repo root  ->  OPENAI_API_KEY=sk-...
python experiment/embed_geometry.py --source embed  --variant plain   # -> RESULTS_plain.md
python experiment/embed_geometry.py --source embed  --variant rich    # -> RESULTS_rich.md
python experiment/embed_geometry.py --source affect                   # -> RESULTS_affect.md
```

## Pre-registered GO (fixed before looking; primary model per source)
- sign-accuracy ≥ 70%, AND
- real RMSE beats the shuffled control by ≥ 25% relative, AND
- ≤ 30% of adversarial pairs mis-captured.

## Results so far
- **`embed`/`plain` → NO-GO** (10-pair set: sign 0.85, beat 24%, adv_miscap 60%): topic word dominates,
  valence bleeds across adversarial pairs.
- **`embed`/`rich` → GO on 10 pairs but NO-GO on 22** (point-3 stress test, `RESULTS_rich.md`): the marginal
  30% was a small-sample artifact — on the harder set adv_miscap is **54.5%**. Rich text rescues only
  strong-valence pairs; weakly-positive entities next to a strong-negative twin still bleed negative.
- **`affect` → GO, decisively** (2026-07-09, `gpt-4o-mini`, 22-pair set, `RESULTS_affect.md`): sign-acc
  **1.00**, beat-shuffled **70%**, adv_miscap **0%**, RMSE 0.177 (vs 0.374 for embed/rich). EVERY previously
  failing pair is fixed (snake_pet +0.5→+0.50, blood_donated +0.3→+0.52, needle_healing +0.2→+0.53, …). The
  adversarial twins now sit at cosine ≈ 0 (near-orthogonal) — the LLM placed "donated blood" (care) far from
  "spilled blood" (threat) despite the shared word. Topical bleed gone: the coordinates are affective, not topical.
  **Honest caveat:** the four axes are valence-structured by design (2 negative-loading, 2 positive), so this
  validates "an LLM can rate affect appraisals from a description well enough to predict valence" — the usable,
  L-safe (offline + cached) coordinate source — rather than a mysterious emergent geometry. Next: build the real
  offline auto-fill pipeline on this source (rate all game entities → cache → field), keeping the exact-entry override.
