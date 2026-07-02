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
python experiment/embed_geometry.py
```

## Pre-registered GO (fixed before looking; evaluated on `text-embedding-3-large`)
- sign-accuracy ≥ 70%, AND
- real RMSE beats the shuffled control by ≥ 25% relative, AND
- ≤ 30% of adversarial pairs mis-captured.

NO-GO → try sentiment-tuned embeddings, or an LLM placing coordinates directly, or keep hand-authoring.
The `τ`/`w0` picked here double as the field's kernel calibration if the gate passes.
