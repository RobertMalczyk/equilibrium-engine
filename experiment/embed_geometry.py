"""Affinity embedding-geometry gate.

Feasibility go/no-go for auto-filling the affinity field from text embeddings. Question:
do off-the-shelf OpenAI embeddings encode AFFECTIVE valence (like/dislike), or only TOPICAL
similarity? If topical, the field's kernel would assign credit to the wrong anchors and no
downstream calibration rescues it -- so this gate runs BEFORE building any auto-fill pipeline.

Method (uses the field's OWN production blend, no new estimator):
  for each held-out entity e, predict its valence from all others as anchors --
      w_a = exp((cos(x_e, x_a) - 1) / tau);   v_hat(e) = sum(w_a v_a) / (sum(w_a) + w0)
  sweep (tau, w0), pick the minimum-LOO-RMSE point (this doubles as the tau/w0 calibration).

Baselines: constant-0, and a SHUFFLED-embedding control (permute vectors among entities --
the real null: if real embeddings don't beat shuffled, the geometry carries no affective signal).

Pre-registered GO (evaluated on the PRIMARY model): sign-accuracy >= 0.70 AND real RMSE beats
the shuffled control by >= 25% relative AND <= 30% of adversarial pairs mis-captured.

Two coordinate SOURCES (‑‑source):
  embed  -> OpenAI text embeddings of the entity text (topical geometry; the original gate).
  affect -> an LLM places each entity on interpretable appraisal axes (threat/disgust/care/delight)
            from its description ONLY; those axes are the coordinates. Tests whether an affect-
            structured geometry interpolates valence where topical embeddings bled.

Run:  python experiment/embed_geometry.py --source embed  --variant rich   -> RESULTS_rich.md
      python experiment/embed_geometry.py --source affect                  -> RESULTS_affect.md
Reads OPENAI_API_KEY from env or ./.env. Coordinates are cached to experiment/.cache/ so reruns and
the offline analysis never re-hit the API (temperature=0 for the affect call).
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
CACHE_DIR = HERE / ".cache"
MODELS = ["text-embedding-3-large", "text-embedding-3-small"]  # primary first
PRIMARY = MODELS[0]

# Coordinate SOURCE (set from argv in main()):
#   "embed"  -> OpenAI text embeddings of the entity text (the original gate; topical geometry).
#   "affect" -> an LLM places each entity on a few interpretable APPRAISAL axes (below), from its
#               name+text ONLY, never seeing the authored valence. Those axes ARE the coordinates,
#               fed through the identical LOO blend. Tests whether an affect-structured geometry
#               interpolates valence where topical embeddings bled. Offline + cached => L-safe.
SOURCE = "embed"
AFFECT_MODEL = (
    "gpt-4o-mini"  # LLM used for --source affect (swap for gpt-4o / a Claude model)
)

# Appraisal axes for --source affect. Deliberately NOT a single "valence/good-bad" axis (that would
# make the blend trivial): valence must EMERGE from the geometry. Two negative-loading, two positive.
AXES = [
    (
        "threat",
        "how physically dangerous or harmful this is to a person (0 harmless, 1 lethal)",
    ),
    (
        "disgust",
        "how revolting or contaminating it is (0 not at all, 1 utterly revolting)",
    ),
    ("care", "how much it nurtures, protects, or loves (0 none, 1 deeply nurturing)"),
    (
        "delight",
        "how much sensory, aesthetic, or spiritual pleasure it brings (0 none, 1 sublime)",
    ),
]

# Which text to embed (only for --source embed): "plain" (object-focused `text`) or "rich"
# (affect/consequence-foregrounding `text_rich`). Cache is keyed by the text STRING.
VARIANT = "plain"

TAU_GRID = [0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.75, 1.0]
W0_GRID = [0.0, 0.1, 0.5, 1.0]
KNN_K = 5
SHUFFLE_SEEDS = list(range(5))
SIGN_MIN = 0.1  # entities with |valence| below this are treated as neutral (no sign)

# Pre-registered thresholds (fixed BEFORE looking at results).
GO_SIGN_ACC = 0.70
GO_RMSE_BEAT = 0.25  # relative improvement over shuffled control
GO_ADV_MISCAP = 0.30


# --- env / IO ----------------------------------------------------------------
def load_dotenv() -> None:
    """Populate os.environ from ./.env (repo root) without overwriting existing vars."""
    for candidate in (Path.cwd() / ".env", HERE.parent / ".env"):
        if candidate.is_file():
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
            return


def load_entities() -> list[dict]:
    data = yaml.safe_load((HERE / "affinity_entities.yaml").read_text(encoding="utf-8"))
    return data["entities"]


def _unit_rows(vecs: np.ndarray) -> np.ndarray:
    """Row-wise unit-normalize; a zero row stays zero (cosine 0 -> neutral prior handles it)."""
    norm = np.linalg.norm(vecs, axis=1, keepdims=True)
    norm[norm == 0.0] = 1.0
    return vecs / norm


def embed(entities: list[dict], model: str) -> np.ndarray:
    """Embed each entity as 'name: text', unit-normalized. Cached per (model, text)."""
    CACHE_DIR.mkdir(exist_ok=True)
    cache_path = CACHE_DIR / f"{model}.json"
    cache = json.loads(cache_path.read_text()) if cache_path.is_file() else {}

    field = "text_rich" if VARIANT == "rich" else "text"
    texts = [
        f"{e['name'].replace('_', ' ')}: {e.get(field) or e['text']}" for e in entities
    ]
    missing = [t for t in texts if t not in cache]
    if missing:
        from openai import OpenAI

        if not os.environ.get("OPENAI_API_KEY"):
            sys.exit(
                "OPENAI_API_KEY not set. Paste it into ./.env (OPENAI_API_KEY=sk-...) and rerun."
            )
        client = OpenAI()
        # batch (order preserved by the API)
        resp = client.embeddings.create(model=model, input=missing)
        for t, d in zip(missing, resp.data):
            cache[t] = d.embedding
        cache_path.write_text(json.dumps(cache))

    return _unit_rows(np.array([cache[t] for t in texts], dtype=float))


def affect_coords(entities: list[dict], model: str) -> np.ndarray:
    """LLM places each entity on the AXES (from name+text only, NOT the valence), unit-normalized.

    One structured JSON call for all entities; cached to .cache/affect_<model>.json keyed by the
    entity text so reruns never re-hit the API. temperature=0 for reproducibility. The authored
    valence is deliberately withheld from the prompt -- the LLM must judge affect from meaning, and
    the LOO blend then reconstructs valence from anchor valences via this geometry.
    """
    CACHE_DIR.mkdir(exist_ok=True)
    cache_path = CACHE_DIR / f"affect_{model}.json"
    cache = (
        json.loads(cache_path.read_text()) if cache_path.is_file() else {}
    )  # {name: [axes]}

    axis_keys = [name for name, _ in AXES]
    missing = [e for e in entities if e["name"] not in cache]
    if missing:
        from openai import OpenAI

        if not os.environ.get("OPENAI_API_KEY"):
            sys.exit(
                "OPENAI_API_KEY not set. Put it in ./.env (OPENAI_API_KEY=sk-...) and rerun."
            )
        axis_lines = "\n".join(f"  - {name}: {desc}" for name, desc in AXES)
        sys_prompt = (
            "You rate entities on affective appraisal axes. For each entity, judge ONLY from its "
            "description, on these axes, each a float in [0,1]:\n" + axis_lines + "\n"
            "Do NOT output an overall good/bad or like/dislike score -- only these axes.\n"
            "Return a JSON object whose KEYS are the exact id tokens shown before the pipe '|' "
            f'(e.g. "gold_coin"), each mapping to an object with exactly the keys {axis_keys}. '
            "Include every id. No commentary."
        )
        listing = "\n".join(f"- {e['name']} | {e['text']}" for e in missing)
        client = OpenAI()
        resp = client.chat.completions.create(
            model=model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": "Rate these entities:\n" + listing},
            ],
        )
        rated = json.loads(resp.choices[0].message.content)

        # robust match: the model may echo the id with spaces or different case.
        def norm(s):
            return str(s).strip().lower().replace(" ", "_")

        by_norm = {norm(k): v for k, v in rated.items()}
        unresolved = []
        for e in missing:
            obj = by_norm.get(norm(e["name"]))
            if obj is None or any(k not in obj for k in axis_keys):
                unresolved.append(e["name"])
                continue
            cache[e["name"]] = [float(obj[k]) for k in axis_keys]
        cache_path.write_text(json.dumps(cache))
        if unresolved:
            sys.exit(
                f"affect: LLM did not return valid axes for {len(unresolved)}: {unresolved[:8]}"
            )

    vecs = np.array([cache[e["name"]] for e in entities], dtype=float)
    return _unit_rows(vecs)


def coordinates(entities: list[dict], model: str, source: str) -> np.ndarray:
    return (
        affect_coords(entities, model) if source == "affect" else embed(entities, model)
    )


# --- the field's blend, vectorized -------------------------------------------
def loo_predict(cos: np.ndarray, val: np.ndarray, tau: float, w0: float) -> np.ndarray:
    """Leave-one-out valence prediction for every entity, using all others as anchors."""
    w = np.exp((cos - 1.0) / tau)
    np.fill_diagonal(w, 0.0)  # hold out self
    num = w @ val
    den = w.sum(axis=1) + w0
    return num / den


def best_fit(cos: np.ndarray, val: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Sweep (tau, w0); return (tau*, w0*, predictions) minimizing LOO RMSE."""
    best = (None, None, None, math.inf)
    for tau in TAU_GRID:
        for w0 in W0_GRID:
            pred = loo_predict(cos, val, tau, w0)
            rmse = float(np.sqrt(np.mean((pred - val) ** 2)))
            if rmse < best[3]:
                best = (tau, w0, pred, rmse)
    return best[0], best[1], best[2]


def rmse(pred: np.ndarray, val: np.ndarray) -> float:
    return float(np.sqrt(np.mean((pred - val) ** 2)))


def sign_accuracy(pred: np.ndarray, val: np.ndarray) -> float:
    mask = np.abs(val) >= SIGN_MIN
    if not mask.any():
        return float("nan")
    return float(np.mean(np.sign(pred[mask]) == np.sign(val[mask])))


# --- metrics -----------------------------------------------------------------
def analyze(model: str, entities: list[dict]) -> dict:
    from scipy.stats import spearmanr

    vecs = coordinates(entities, model, SOURCE)
    cos = np.clip(vecs @ vecs.T, -1.0, 1.0)
    result = analyze_geometry(model, entities, cos)
    # Spearman is an extra report diagnostic. The offline gate needs only NumPy.
    val = np.array([e["valence"] for e in entities], dtype=float)
    iu = np.triu_indices(len(val), k=1)
    rho, _ = spearmanr(cos[iu], np.outer(val, val)[iu])
    return {**result, "spearman": float(rho)}


def analyze_geometry(model: str, entities: list[dict], cos: np.ndarray) -> dict:
    """Run the pre-registered checks on supplied geometry, with no credential or API access."""
    val = np.array([e["valence"] for e in entities], dtype=float)
    names = [e["name"] for e in entities]

    tau, w0, pred = best_fit(cos, val)
    real_rmse = rmse(pred, val)
    sacc = sign_accuracy(pred, val)

    const_rmse = rmse(np.zeros_like(val), val)

    # shuffled-embedding control: permute vectors among entities, redo the full sweep.
    shuffled = []
    for seed in SHUFFLE_SEEDS:
        perm = np.random.RandomState(seed).permutation(len(val))
        cshuf = cos[np.ix_(perm, perm)]
        _, _, ps = best_fit(cshuf, val)
        shuffled.append(rmse(ps, val))
    shuf_rmse = float(np.mean(shuffled))
    beat = (shuf_rmse - real_rmse) / shuf_rmse if shuf_rmse > 0 else 0.0

    # kNN valence-sign purity (non-neutral entities).
    idx_sign = [i for i in range(len(val)) if abs(val[i]) >= SIGN_MIN]
    purity = []
    for i in idx_sign:
        order = np.argsort(-cos[i])
        neigh = [j for j in order if j != i][:KNN_K]
        same = [
            np.sign(val[j]) == np.sign(val[i]) for j in neigh if abs(val[j]) >= SIGN_MIN
        ]
        if same:
            purity.append(np.mean(same))
    knn_purity = float(np.mean(purity)) if purity else float("nan")

    # adversarial pairs: cosine + whether the blend got each member's sign right.
    pairs: dict[str, list[int]] = {}
    for i, e in enumerate(entities):
        if e.get("group") == "adversarial":
            pairs.setdefault(e["pair"], []).append(i)
    adv_rows, miscap = [], 0
    for pid, members in sorted(pairs.items()):
        if len(members) != 2:
            continue
        a, b = members
        c = float(cos[a, b])
        # mis-captured = topical bleed flips at least one member's predicted sign.
        wrong = (np.sign(pred[a]) != np.sign(val[a])) or (
            np.sign(pred[b]) != np.sign(val[b])
        )
        miscap += int(wrong)
        adv_rows.append(
            {
                "pair": pid,
                "cos": c,
                "a": names[a],
                "va": float(val[a]),
                "pa": float(pred[a]),
                "b": names[b],
                "vb": float(val[b]),
                "pb": float(pred[b]),
                "miscaptured": bool(wrong),
            }
        )
    adv_miscap = miscap / len(adv_rows) if adv_rows else float("nan")

    return {
        "model": model,
        "n": len(val),
        "tau": tau,
        "w0": w0,
        "real_rmse": real_rmse,
        "const_rmse": const_rmse,
        "shuffled_rmse": shuf_rmse,
        "beat_shuffled": beat,
        "sign_acc": sacc,
        "knn_purity": knn_purity,
        "adv_miscap": adv_miscap,
        "adv_rows": adv_rows,
    }


def go_nogo(r: dict) -> tuple[bool, list[str]]:
    checks = [
        (
            r["sign_acc"] >= GO_SIGN_ACC,
            f"sign_acc {r['sign_acc']:.2f} >= {GO_SIGN_ACC}",
        ),
        (
            r["beat_shuffled"] >= GO_RMSE_BEAT,
            f"beat_shuffled {r['beat_shuffled']:.1%} >= {GO_RMSE_BEAT:.0%}",
        ),
        (
            r["adv_miscap"] <= GO_ADV_MISCAP,
            f"adv_miscap {r['adv_miscap']:.1%} <= {GO_ADV_MISCAP:.0%}",
        ),
    ]
    return all(c for c, _ in checks), [
        f"{'PASS' if c else 'FAIL'}  {m}" for c, m in checks
    ]


def render(results: list[dict]) -> str:
    tag = "affect-coords" if SOURCE == "affect" else f"embed/{VARIANT}"
    L = [f"# Affinity geometry gate — RESULTS (source: {tag})", ""]
    prim = next(r for r in results if r["model"] == PRIMARY)
    ok, checks = go_nogo(prim)
    L += [f"**Verdict (primary = `{PRIMARY}`): {'GO' if ok else 'NO-GO'}**", ""]
    L += ["Pre-registered checks:"] + [f"- {c}" for c in checks] + [""]
    L += [
        "| model | tau | w0 | RMSE | const | shuffled | beat | sign_acc | kNN | adv_miscap | spearman |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        L.append(
            f"| {r['model']} | {r['tau']} | {r['w0']} | {r['real_rmse']:.3f} | "
            f"{r['const_rmse']:.3f} | {r['shuffled_rmse']:.3f} | {r['beat_shuffled']:.1%} | "
            f"{r['sign_acc']:.2f} | {r['knn_purity']:.2f} | {r['adv_miscap']:.1%} | {r['spearman']:.2f} |"
        )
    L += [
        "",
        f"## Adversarial pairs ({PRIMARY})",
        "",
        "| pair | cos | a (val→pred) | b (val→pred) | mis-captured |",
        "|---|---|---|---|---|",
    ]
    for row in prim["adv_rows"]:
        L.append(
            f"| {row['pair']} | {row['cos']:.2f} | {row['a']} ({row['va']:+.1f}→{row['pa']:+.2f}) | "
            f"{row['b']} ({row['vb']:+.1f}→{row['pb']:+.2f}) | {'YES' if row['miscaptured'] else 'no'} |"
        )
    L += [
        "",
        "_Mis-captured = the blend predicts the wrong sign for at least one member "
        "(the geometry placed opposite-valence twins too close)._",
        "",
    ]
    return "\n".join(L)


def main() -> None:
    global VARIANT, SOURCE, PRIMARY
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1250
    except Exception:
        pass
    if "--variant" in sys.argv:
        VARIANT = sys.argv[sys.argv.index("--variant") + 1]
    if VARIANT not in ("plain", "rich"):
        sys.exit(f"unknown --variant {VARIANT!r} (use plain|rich)")
    if "--source" in sys.argv:
        SOURCE = sys.argv[sys.argv.index("--source") + 1]
    if SOURCE not in ("embed", "affect"):
        sys.exit(f"unknown --source {SOURCE!r} (use embed|affect)")

    models = [AFFECT_MODEL] if SOURCE == "affect" else MODELS
    PRIMARY = models[0]
    load_dotenv()
    entities = load_entities()
    results = [analyze(m, entities) for m in models]
    out = render(results)
    name = "RESULTS_affect.md" if SOURCE == "affect" else f"RESULTS_{VARIANT}.md"
    outfile = HERE / name
    outfile.write_text(out, encoding="utf-8")
    print(out)
    ok, _ = go_nogo(next(r for r in results if r["model"] == PRIMARY))
    tag = "affect-coords" if SOURCE == "affect" else f"embed/{VARIANT}"
    print(
        f"\n==> {'GO' if ok else 'NO-GO'} (source={tag}, written to experiment/{outfile.name})"
    )


if __name__ == "__main__":
    main()
