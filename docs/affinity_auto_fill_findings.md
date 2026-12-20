# Affinity auto-fill — findings & rulings (2026-07-02)

> Historical analysis. See [live learning](live_affinity.md) for the implemented update and
> [offline compilation](affinity_build.md) for the data path. Captures two `fable`-model verification passes plus
> a repo verification, all on the question: **can the affinity field be filled automatically instead of
> hand-authored, and can it adapt in realtime from play?** Design of record for the field itself:
> `docs/diagrams/affinity_field.md` (+ the private `Ideas/affinity_field_unification.md`).

## 0. The goal
Today `coordinates`, `anchors`, and the kernel constants `tau`/`w0` of the affinity field are
hand-authored. The goal is to **populate the affinity matrix automatically** — from data and/or the
course of the game — rather than by hand. This is **greenfield**: no dataset exists (persona
`affinities` are empty bar a `cabbage_soup` fixture); the only realistic authored source is
**character backstory prose**.

## 1. MuyGPs (arXiv 2104.14581) — verdict: OVERKILL, wrong slice
`Affinity-field-input/2104.14581v1.pdf` is *MuyGPs: scalable GP hyperparameter estimation via
leave-one-out cross-validation over nearest neighbors* (Matérn kernel, LOO-CV MSE objective, L-BFGS-B,
k-NN sparsity → O(k³)). Assessment:

- MuyGPs is a **hyperparameter-estimation** method. It consumes `(x, y)` pairs; it does **not** produce
  coordinates or anchors. So it addresses only the `tau`/`w0`/kernel slice — roughly **1/3** of the
  hand-authoring burden. Coordinates need offline **text embeddings**; anchor valences need **LLM
  extraction from backstory** + human review. Neither is in the paper.
- Its headline contribution (k-NN sparsification, avoiding the likelihood) targets **n ≈ 10⁵**; here
  `n` = a handful of anchors, so that machinery is **moot**. Exact LOO-CV over our data is a
  milliseconds-scale grid search.
- Kernel match: the field's `exp((cos−1)/τ)` on unit vectors **is** the RBF/Gaussian kernel on the
  sphere (the ν→∞ limit of Matérn). The field is a **Nadaraya-Watson smoother** with a neutral prior,
  **not** kriging — kriging's `K⁻¹` can yield negative weights that would break the `explain()`
  contract. **Keep the NW form; borrow only the LOO-CV *idea*.**
- **Biggest risk (independent of MuyGPs):** off-the-shelf text embeddings encode **topical**, not
  **affective**, similarity — "snake" and "beloved pet snake" can sit close yet carry opposite valence.
  No hyperparameter calibration fixes bad geometry.

**Recommendation:** build the offline pipeline below with plain kernel regression + exact LOO-CV grid
search. Do **not** implement MuyGPs; keep the paper as the conceptual justification for likelihood-free
LOO-CV and as an upgrade path only if a real labeled corpus (n ≥ ~10⁴) ever materializes.

### Offline auto-fill pipeline
1. **backstory → LLM extracts anchor candidates** `(entity, valence; per-dim tuple for agents)` + human
   review of valences.
2. **offline text embeddings → coordinates** (embed `name + short description`, unit-normalize, cache to
   frozen config).
3. **exact LOO-CV grid search → `tau`, `w0`** (held out against authored entries).

## 2. Realtime (in-tick) affinity — verdict: VIABLE under condition T1
The owner narrowed the working definition of determinism for this branch:

> **Determinism = replay-reproducibility given (state, history)** — same input state + one history →
> same tick output. NOT "the field is a frozen function forever."

This is the standard notion for a stateful system (the relation dynamics already rely on it), so a
field that **changes during play** is not a determinism violation. That moves the question onto
**control-loop stability** and **byte-identical goldens**, judged against `engine/stability.py`
(spectral radius < 1 / Jury margin) and `docs/control_interpretation.md` (every state is a leaky
first-order integrator `x[n+1]=a·x+b·u+drift+couplings`).

**Three topologies — the deciding distinction is whether the deposit into `v_a` reads anything
downstream of `v_a`:**

- **T1 — exogenous update (SAFE by construction).** `v_a` is updated from the **raw exogenous event
  magnitude** only. The stacked `(v, x)` Jacobian is **block-triangular** → spectral radius
  `max(ρ_inner, a_v) < 1` → the existing stability check passes with **zero margin consumed**. Any
  `v` half-life is fine (it's a believability knob, not a stability knob).
- **T2 — perception-modulated (confirmation bias):** deposit uses the filtered signal
  `v[n+1]=a_v·v+b_v·u·(1+g·v)` → a self-loop with a **time-varying pole** `a_v+b_v·g·u`. Admissible
  only with an explicit gain bound / Jury margin.
- **T3 — state-derived:** experience computed from inner states → a genuine 2-cycle (the affinity
  analog of anger⇄stress). Admissible only with an explicit Jury margin.

**Rule of thumb:** *the field may read the world; it may not read itself or the states it drives —
cross that line and you owe a Jury margin.*

### Minimal L-safe realtime mechanism (T1)
```
v_a[n+1] = clamp_signed( a_v·v_a[n] + b_v·w̄_a(e)·experience_raw[n] + (1−a_v)·v_authored )
valence(e) = Σ_a w̄_a(e)·v_a[n]          # same blend, live v; geometry / τ / w0 / coords FROZEN
factor     = 1 + gain·sign·valence(e)    # unchanged filter seam
```
- Setpoint = **`v_authored`** (backstory prejudice as the homeostatic rest point); `w̄_a(e)` is the
  frozen kernel credit assignment (reuses `explain()`'s output).
- `a_v = 2^(-dt/half_life_v)` with `half_life_v ≫ max inner half-life` (days-scale: prejudice, not mood).
- Clamp-reliance bound (avoid the §4 saturation smell): `b_v·u_max·w̄_max ≤ (1−a_v)(1−|v_authored|)`.
  Keep `g ≤ 1` so `1+g·v ≥ 0` never flips a channel's sign.
- **Opt-in byte-identical:** with the adaptive block off, never construct `v` state — read
  `Anchor.value` on the exact existing path; empty-field identity gate preserved.
- **`explain()` preserved & extended:** return `(anchor, w, v_current, v_authored)` — every judgment
  still decomposes into per-anchor parts, now with drift provenance.
- **Test with existing machinery:** `state_response` on `v_noble` asserting `relies_on_clamp` is False;
  extend `linearized_matrix` offline and assert it is block-triangular (zero `x→v` row) with
  `spectral_radius` equal to the baseline.

### Stays OUT (reasons independent of determinism)
- **Online geometry adaptation** (moving/adding anchors, adapting τ/w0 in-tick) — makes `Σw`
  state-dependent → blend nonlinear → linearization + contraction die, and needs in-tick
  optimization/LLM (hard-forbidden). **Freezing coordinates/anchors is now a stability requirement.**
- **T2/T3 as a default** — they spend the inner loop's knife-edge margin.
- Any design whose `v_∞` relies on clamp saturation.

### Real risk = double-counting (calibration, not stability)
One betrayal by Bob books **twice**: into `trust[Bob]` (per-individual relation) and `v[noble]`
(category prior). Complementary in mechanism (relations can't generalize to a *new* noble; the field
can) but must be gain-budgeted: keep `b_v` small vs relation event gains, and **never let the
`v`-update read relation state** (that would be T3).

## 3. Repo verification (the two open questions from the realtime pass)
1. **Is the event magnitude state-derived?** **No — it is exogenous.** `engine/mapper.py` sets the raw
   channel value to `event.intensity` (e.g. `betrayal` ← `value=event.intensity`). State-dependence
   enters **later**, in `engine/relation_filter.py`, via `affective_bias = 0.5·trust + 0.4·respect −
   0.7·resentment` (and the betrayal exception keyed on `trust`). **Caveat from pipeline order**
   (`relation_filter → affinity_filter`): the value arriving *at* the affinity stage is already
   state-tainted, so a realtime `v`-update **must tap the raw pre-relation-filter event**
   (`event.intensity`), otherwise it is accidentally T3.
2. **Snapshot semantics.** `engine/update.py` reads the **frozen start-of-tick snapshot** only. A `v_a`
   state would integrate with the exact engine template (`decay·old + (1−decay)·setpoint + drift +
   deposits`, commit clamps), read frozen, with the `z^-1` one-tick delay meaning the drifted valence
   affects the **next** tick's filtering — feed-forward within a tick preserved. Anchors are known
   config, so all `v_a` seed cleanly from `v_authored` (no dynamic row creation).
3. **Wiring gap (new).** The `betrayal` channel carries a `source` but **no `target`**, and
   `affinity_filter` only touches `target`-tagged channels — so the field does **not** see betrayal
   today. A category update ("nobles keep betraying me → `v[noble]` drifts") needs the **source entity
   to have coordinates** (kernel credit assignment) + **category tagging** on the event. That is the
   **People stages A/B**, not stage-1 (objects/scalar).

## 4. Next step — the embedding-geometry gate (run BEFORE building anything)
A cheap (~1–2h) go/no-go: **do off-the-shelf embeddings encode affective valence or only topical?** If
not, nothing downstream rescues it.

- **Dataset (author ~50–60 entities):** `(name, description, valence ∈ [−1,1])` — ~30 clear anchors,
  ~10 same-topic/same-valence clusters, and **~8–12 adversarial pairs** (topically near, affectively
  opposite: snake/beloved-pet-snake, wine/poisoned-wine, hearth-fire/arson, loyal-dog/rabid-dog,
  letter-from-home/ransom-note).
- **Method:** embed `"name: description"`, unit-normalize, cache; **LOO reconstruction using the
  field's own blend**, sweeping `τ`, `w0` (doubles as the τ/w0 calibration).
- **Metrics + baselines:** LOO RMSE + sign-accuracy; baselines = constant-0 **and shuffled-embedding
  control** (the real null); kNN valence purity; adversarial mis-capture count; Spearman(cosine, vᵢ·vⱼ).
- **Pre-registered GO (fix before looking):** sign-accuracy ≥ 70%, RMSE beats shuffled by ≥ 25%
  relative, ≤ 30% of adversarial pairs mis-captured. Else NO-GO → sentiment-tuned embeddings, or an LLM
  placing coordinates directly, or keep hand-authoring.
- **Embedding backend: OpenAI** (decided 2026-07-02). `text-embedding-3-large` primary,
  `text-embedding-3-small` as the weak-model control. Harness lives in `experiment/`
  (`affinity_entities.yaml` + `embed_geometry.py`); key via a gitignored `./.env`.

### Gate result (2026-07-02) — depends on the text, not the model
Two input variants, same entities (`experiment/RESULTS_{plain,rich}.md`):
- **`plain`** (object-focused text, e.g. "a cup of fine wine") → **NO-GO**: sign-acc 0.85, beat-shuffled
  24%, **adv_miscap 60%**. The topic word dominates the embedding; the blend bleeds valence across
  adversarial pairs (wine ↔ poisoned wine, both sign-flipped). Confirms the topical-vs-affective risk.
- **`rich`** (affect/consequence-foregrounding text, e.g. "wine laced with a poison that will kill
  whoever drinks it") → **GO** (marginal): sign-acc 0.94, beat-shuffled 40%, **adv_miscap 30%** (exactly
  at the threshold). wine/dog/fire pairs fixed. **Residual failures:** `snake_pet` (very strong topic
  word), and two low-magnitude positives (`knife_kitchen` +0.1, `mushroom_edible` +0.3) that flip slightly
  negative next to a strong negative twin.

**Reading:** embeddings CAN carry affect if the text foregrounds it — but that is precisely the case where
game-world descriptions are naturally affect-laden. The viable shape is a **hybrid**: affect-rich
descriptions back the generic landscape, and the handful of stubborn context-flipped entities ride the
**exact-entry override** (which already exists for exactly this). τ=0.1, w0=0 fall out as the calibrated
kernel constants. Caveat: `rich` shifts some authoring into the description — not free, but a fair proxy.

### Point-3 stress test (2026-07-04) — the marginal rich GO was a small-sample artifact
Expanding to **22 adversarial pairs** flips `embed`/`rich` to **NO-GO** (adv_miscap **54.5%**, sign-acc 0.83).
Rich text rescues only strong-valence pairs; weakly-positive entities next to a strong-negative twin
(blood_donated, cat_stray, needle_healing, …) still bleed negative. Raw embeddings-as-coordinates do NOT
robustly encode fine affective distinctions, and the override is no longer "a handful" (12/22 fail).

### `--source affect` (2026-07-09) — the winner: LLM appraisal-axis coordinates
Instead of text embeddings, an LLM (`gpt-4o-mini`, temp 0, one cached JSON call) places each entity on four
appraisal axes (threat/disgust/care/delight) from its description ONLY, never the valence; those axes are the
coordinates through the identical LOO gate. On the 22-pair set: **GO decisively** — sign-acc **1.00**,
beat-shuffled **70%**, adv_miscap **0%**, RMSE 0.177 (vs 0.374 embed/rich). Every previously-failing pair is
fixed; adversarial twins sit at cosine ≈ 0 (near-orthogonal) because "donated blood" (care) and "spilled blood"
(threat) land in different regions despite the shared word. **Honest caveat:** the axes are valence-structured
by design, so this validates *"an LLM can rate affect appraisals from a description well enough to predict
valence"* — a usable, offline+cached, L-safe coordinate source — not an emergent geometry. This is the chosen
direction. **NEXT: build the real offline auto-fill pipeline on this source** (LLM rates all game entities →
cache to frozen config → field blend), keeping the exact-entry override and the realtime T1 option open.
