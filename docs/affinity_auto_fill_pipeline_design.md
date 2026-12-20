# Affinity auto-fill pipeline — design (affect-coords source)

> Historical design. The [implemented builder](affinity_build.md) accepts local ratings.
> Generated entries live in `baseline` so they cannot mask [runtime learning](live_affinity.md).
> The demonstration uses a prebuilt index of latent text embeddings for objects and people.
> A local model is required only when rebuilding it.
>
> Original proposal based on `docs/affinity_auto_fill_findings.md` (affect-coords =
> decisive GO: sign-acc 1.00, adv_miscap 0% on the 22-pair set) and `docs/diagrams/affinity_field.md`
> (the runtime field). Goal: fill the field's config **automatically** from an LLM affect-rater —
> **offline, cached, frozen** — so the tick stays pure deterministic arithmetic (L-safe).

## 1. Runtime contract (what the offline build must produce)
The frozen `affinity_field:` / `affinities:` config consumed by `engine/affinity_field.py` +
`engine/filters.lookup`:
- `coordinates`: entity → unit vector = the LLM **appraisal axes** (objects: threat/disgust/care/delight).
- `anchors`: sparse `a → (coord, value)` — valence landmarks the blend interpolates from.
- exact table `affinities`: entity → value — the **EXACT-ENTRY OVERRIDE** (byte-exact; hand entries win).
- `tau`, `w0`: kernel constants (the gate found **τ=0.1, w0=0**).

Runtime = pure arithmetic over this frozen config (`v̂=Σw·v/(Σw+w0)`, `w=exp((cos−1)/τ)`, + override).
**No LLM / embedding / optimization in the tick, ever.**

## 2. Pipeline stages (offline build; mirrors the `calibration/` pattern)
- **S0 — Entity manifest:** `{name, description, category: object|agent}` for the game vocabulary. The one
  authoring input; sourced from game data / backstory prose (itself LLM-extractable). Closed & versioned.
- **S1 — Appraisal rater** (LLM, offline, cached, temp 0): objects → `(threat, disgust, care, delight)` ∈
  [0,1]⁴; one batched JSON call; cached by canonical name. Promote `experiment/embed_geometry.affect_coords`
  into a real module. Deterministic given the cache.
- **S2 — Coordinates + valence:**
  - `coordinate` = unit-normalized axis vector (frozen).
  - `valence` = **the field blend itself** over the curated anchor set, *evaluated OFFLINE per entity* and
    frozen as an exact entry → O(1) + byte-exact at runtime. The field is its own valence readout; the gate
    validated it end-to-end (adv_miscap 0%). No separate readout head needed.
- **S3 — Assemble frozen config:** write `coordinates` + `anchors` + `τ/w0` + per-entity exact `affinities`.
  Opt-in discipline: empty field ⇒ identity; **existing hand-authored entries win** (exact-entry override)
  ⇒ legacy goldens byte-identical.
- **S4 — Validation gate:** re-run the LOO gate (`experiment/embed_geometry.py --source affect`) on the
  labeled **22-pair adversarial fixture** on every rebuild; block the build if sign-acc / adv_miscap regress.
  The gate becomes a **permanent regression test**, not a one-off.

## 3. Anchor set
Anchors are the sparse valence landmarks the blend interpolates from for **un-rated (runtime-novel)**
entities. Curate ~20–40 clear, well-spread objects with authored valences (the current clear-anchor set is
the seed). Known entities never hit the blend at runtime (exact entries), so anchors matter for: (a)
generalization to novel entities, (b) the People-B persistent prior, (c) realtime-T1 credit assignment.

## 4. Objects vs Agents (two rater configs)
- **Objects — field stage 1 (ready):** axes threat/disgust/care/delight → scalar valence. Validated.
- **Agents — field stages 2–3 (People A/B):** the field must emit **per-dim priors** (trust / respect /
  resentment), not a scalar. Design: the rater scores a person-**category** ("a proud noble", "a street
  thief") directly on `prior_trust / prior_respect / prior_resentment` (the relation dims). These become the
  per-dim anchor components (diagram §2): they SEED a stranger's first impression (A) and remain a persistent
  category prior under lived relations (B). Gated by the existing relation dynamics — **no new loop**.
  Coordinates for people: shared appraisal space vs a person-descriptor rating — decide in the agent sub-design.

## 5. Determinism / L-safety mapping
- LLM + any fitting run **OFFLINE**, cached, frozen into config. Runtime tick = pure arithmetic ⇒ bit-for-bit
  replay-reproducible (the narrowed determinism definition for this branch).
- **Opt-in byte-identical:** field empty = identity; existing `affinities` entries ride the exact-entry override.
- **Frozen geometry is now a STABILITY requirement** (per the realtime-T1 ruling in
  `docs/affinity_auto_fill_findings.md` §2): coordinates/anchors never move in-tick.
- **Realtime T1 composes on top:** a category's live-drifting valence uses the frozen affect-derived valence
  as its setpoint `v_authored`; the offline pipeline and the optional realtime layer stack cleanly.

## 6. Rebuild triggers & novel entities (the open fork)
- **CLOSED / authored vocabulary (recommended default):** rate the whole manifest offline; every entity is an
  exact entry; the blend/coordinates serve only People-B + realtime. Rebuild when content is added.
- **OPEN / generative vocabulary:** a runtime-novel entity has no coordinate (can't call the LLM in-tick).
  Handle at the perception seam: unknown ⇒ **neutral (0) this session, queued for the next OFFLINE batch**.
  Never blocks the tick, never calls out in-tick.

## 7. Decisions (resolved 2026-07-14; D4 deferred)
- **D1 Vocabulary → CLOSED / authored.** Rate the whole manifest offline; every entity is an exact entry;
  geometry/anchors serve only People-B + realtime T1. Rebuild when content is added.
- **D2 Valence readout → FIELD BLEND over anchors, offline-evaluated** (most consistent, already validated).
- **D3 Rater model → `gpt-4o-mini`** (worked in the gate; offline + cached, so cheap and re-runnable).
- **D4 Agent axes → DEFERRED** to the People A/B sub-design. Proposed: direct per-dim
  (trust/respect/resentment) rating of person-categories; confirm before building.

## 8. Build order
1. Promote `affect_coords` → a real offline rater module + cache (outside `experiment/`).
2. **Objects:** manifest → rate → blend-evaluate → write `affinity_field`/`affinities` → validate on the
   22-pair fixture → confirm base goldens byte-identical.
3. Wire the stage-1 lookup to the frozen config (the seam already exists behind `filters.lookup`).
4. **Agents (People A/B)** as a follow-up, after D4.
5. (Optional) realtime T1 category drift on top.
