# Affinity embedding-geometry gate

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
- **`affect` → PENDING RUN** (harness ready; `RESULTS_affect.md` not yet generated). This is the current
  candidate: if the LLM's appraisal geometry separates the pairs the embedding geometry could not, it becomes
  the viable, generalizing, L-safe (offline + cached) coordinate source. Caveat to watch: the appraisal axes
  encode valence by construction, so the test is really "does the LLM place entities from *description alone*
  into an affect space where valence-similar things cluster" — inspect the adversarial table, not just the verdict.
