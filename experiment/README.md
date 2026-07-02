# Affinity embedding-geometry gate

A cheap (~1–2h, fractions of a cent) **go/no-go** feasibility check to run **before** building any
affinity auto-fill pipeline. Full rationale: `docs/affinity_auto_fill_findings.md` §4.

**Question:** do off-the-shelf OpenAI text embeddings encode **affective** valence (like/dislike), or
only **topical** similarity? If topical, the field's kernel assigns credit to the wrong anchors and no
downstream calibration rescues it — so this gates everything.

## Files
- `affinity_entities.yaml` — ~50 hand-labeled entities `(name, valence ∈ [−1,1], text)`, incl. ~10
  **adversarial pairs** (topically near, affectively opposite: snake / pet snake, wine / poisoned wine …).
- `embed_geometry.py` — embeds via OpenAI, runs leave-one-out reconstruction with the **field's own
  blend** (`v̂=Σw·v/(Σw+w0)`, `w=exp((cos−1)/τ)`), sweeps `τ`/`w0`, computes metrics + a shuffled-
  embedding null control, and prints a pre-registered GO/NO-GO.
- `RESULTS.md` — generated report (verdict, metrics table, adversarial-pair table).
- `.cache/` — cached embeddings (gitignored; reruns never re-hit the API).

## Run
```
# key: paste into ./.env at the repo root  ->  OPENAI_API_KEY=sk-...
python experiment/embed_geometry.py --variant plain   # object-focused `text`      -> RESULTS_plain.md
python experiment/embed_geometry.py --variant rich    # affect-foregrounding text  -> RESULTS_rich.md
```

## Pre-registered GO (fixed before looking; evaluated on `text-embedding-3-large`)
- sign-accuracy ≥ 70%, AND
- real RMSE beats the shuffled control by ≥ 25% relative, AND
- ≤ 30% of adversarial pairs mis-captured.

## Result (2026-07-02)
- **`plain` → NO-GO** (sign 0.85, beat 24%, adv_miscap **60%**): object-focused text is dominated by the
  topic word, so the blend bleeds valence across adversarial pairs (wine/poisoned wine both sign-flipped).
- **`rich` → GO** (sign 0.94, beat 40%, adv_miscap **30%**, at threshold): text that foregrounds the
  affective consequence/behaviour separates most pairs (wine/dog/fire fixed). Residual failures: `snake_pet`
  (strong topic word) + two low-magnitude positives (`knife_kitchen` +0.1, `mushroom_edible` +0.3) — exactly
  the handful the **exact-entry override** is meant to carry.

**Takeaway:** the hybrid path is alive — affect-rich descriptions back the generic landscape; a few stubborn
context-flipped entities ride the exact-entry override. The `τ`/`w0` picked here (τ=0.1, w0=0) double as the
field's kernel calibration. Caveat: `rich` moves some authoring into the description (fair proxy for real
game-world entity text, which is naturally affect-laden — but not free).
