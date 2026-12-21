"""Offline affect regression and export of compact scene geometry."""

import csv
import hashlib
import json
from zipfile import ZipFile

import numpy as np

from experiment.atlas_words import DATA, ROOT, lexicon, source
from experiment.build_semantic import MODEL, REVISION, local_encoder


def inputs():
    rows = lexicon()
    for r in rows:
        r["key"] = "wn/" + r["sense"]
    inn = json.loads((ROOT / "data/human/inn.json").read_text())
    for i, base in enumerate(inn["food"]):
        for j, cue in enumerate([""] + inn["cues"]):
            text = base + (". " + cue if cue else "")
            rows.append(
                dict(
                    group="scene",
                    label=text,
                    description=text,
                    key=f"inn/{i}/{j}",
                    score=inn["rows"][0]["before"][11 * i + j],
                )
            )
    model = json.loads((ROOT / "data/layers/model.json").read_text())["interests"]
    with source("glasgow.csv").open(encoding="latin1") as f:
        ratings = {
            w.lower(): (float(v) - 5) / 4
            for w, _, _, _, _, v, *_ in list(csv.reader(f))[2:]
            if w.isalpha()
        }
    return rows, model, ratings


def embed(texts):
    texts = list(dict.fromkeys(texts))
    digest = hashlib.sha256(json.dumps([MODEL, REVISION, texts]).encode()).hexdigest()[
        :16
    ]
    cache = ROOT / "build" / f"vectors-{digest}.npy"
    if not cache.exists():
        np.save(cache, local_encoder()(texts))
    return dict(zip(texts, np.load(cache), strict=True))


def prepare(rows, model, ratings):
    texts = [
        *ratings,
        *model["items"],
        *(r["label"] for r in rows),
        *(r["label"] + ". " + r["description"] for r in rows if r["group"] != "scene"),
    ]
    v = embed(texts)
    rows = [r for r in rows if r["label"] not in {"gang-rape", "paw"}]
    portraits = (DATA / "portraits.txt").read_text(encoding="utf-8").splitlines()
    v.update(embed(portraits))
    for i, text in enumerate(portraits):
        rows.append(
            dict(group="portrait", label=text, description=text, key=f"portrait/{i}")
        )
    return rows, v


def unit(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def fit(rows, model, ratings, v):
    labels = [r["label"] for r in rows]
    lex = ["sense" in r for r in rows]
    names = np.array([v[w] for w in labels])
    gloss = np.array(
        [
            v[w + ". " + r["description"]] if keep else v[w]
            for r, w, keep in zip(rows, labels, lex, strict=True)
        ]
    )
    coords = unit(0.65 * names + 0.35 * gloss)
    test = [i for i, w in enumerate(labels) if w in ratings]
    pool = sorted(
        ratings.keys() - set(labels), key=lambda w: hashlib.sha256(w.encode()).digest()
    )
    valid, train = pool[: len(pool) // 5], pool[len(pool) // 5 :]

    def ridge(keys, lam, queries):
        x = np.array([v[w] for w in keys], dtype=float)
        y = np.array([ratings[w] for w in keys])
        mu = x.mean(axis=0)
        x -= mu
        beta = np.linalg.solve(x.T @ x + lam * np.eye(x.shape[1]), x.T @ (y - y.mean()))
        return np.clip(y.mean() + (queries - mu) @ beta, -1, 1)

    def metrics(words, pred, average):
        y = np.array([ratings[w] for w in words])
        return dict(
            n=len(words),
            mae=float(np.abs(y - pred).mean()),
            baseline=float(np.abs(y - average).mean()),
            r=float(np.corrcoef(y, pred)[0, 1]),
        )

    def mean(words):
        return np.mean([ratings[w] for w in words])

    validation = {}
    for lam in (0.03, 0.3, 1, 3, 10, 30):
        pred = ridge(train, lam, np.array([v[w] for w in valid]))
        validation[lam] = metrics(valid, pred, mean(train))
    best = min(validation, key=lambda x: validation[x]["mae"])
    unseen = ridge(pool, best, coords)
    results = {}
    for g in ("all", "food", "act", "place", "role", "look"):
        ids = [i for i in test if g == "all" or rows[i]["group"] == g]
        results[g] = metrics([labels[i] for i in ids], unseen[ids], mean(pool))
    # Only after the benchmark, refit on the complete population.
    scores = ridge(list(ratings), best, coords)
    bank = np.array([v[w] for w in model["items"]])
    sim = coords @ bank.T
    slope = np.array(model["slopes"])
    for i, r in enumerate(rows):
        if r["group"] != "scene":
            r["score"] = round(float(scores[i]), 6)
        if r["group"] == "act" and sim[i].max() > 0.35:
            weights = np.exp((sim[i] - sim[i].max()) / 0.065)
            strength = min(1.0, (float(sim[i].max()) - 0.35) / 0.35)
            r["slopes"] = (strength * weights @ slope / weights.sum()).round(6).tolist()
    # Separate the word affect task from transfer during play. Give the
    # disambiguating description more weight in the latter (scar vs scarf).
    spatial = unit(0.2 * names + 0.8 * gloss)
    positions = {w: i for i, w in enumerate(labels)}
    checks = {}
    for pair in (
        "scar/scarf",
        "cloak/cloakroom",
        "thief/stole",
        "hug/hug-me-tight",
        "wine/red wine",
        "tavern/pub",
        "thief/robber",
        "mask/veil",
        "baker/bakery",
        "dance/dancer",
        "smile/smirk",
        "gardening/garden",
        "forest/woodshed",
        "knight/squire",
        "bread/white bread",
        "prison/parole",
        "hug/kiss",
    ):
        i, j = (positions[w] for w in pair.split("/"))
        checks[pair] = [float(x[i] @ x[j]) for x in (coords, spatial)]
    return spatial, dict(
        words=len(ratings),
        train=len(train),
        validation=validation,
        penalty=best,
        test=results,
        cosines=checks,
    )


def main():
    rows, model, ratings = inputs()
    rows, v = prepare(rows, model, ratings)
    coords, report = fit(rows, model, ratings, v)
    DATA.mkdir(exist_ok=True)
    # Recompute similarities after packing so the graph uses exported vectors.
    packed = coords.astype("<f2")
    (DATA / "vectors.f16").write_bytes(packed.tobytes())
    x = unit(packed.astype(float))
    links = []
    cutoff = 0.45
    for start in range(0, len(x), 256):
        sim = x[start : start + 256] @ x.T
        for i, row in enumerate(sim, start):
            for j in np.flatnonzero(row[:i] >= cutoff):
                links.append([i, int(j), round(float(row[j]), 6)])
    info = dict(
        model=MODEL,
        revision=REVISION,
        dim=x.shape[1],
        cutoff=cutoff,
        features=model["features"],
        center=model["center"],
        rows=rows,
        edges=links,
    )
    for name, obj in [("catalog", info), ("evaluation", report)]:
        (DATA / f"{name}.json").write_text(
            json.dumps(obj, indent=2 if name != "catalog" else None, allow_nan=False)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
    with ZipFile(source("wordnet.zip")) as z:
        license_text = z.read("wordnet/LICENSE").decode("ascii")
        (DATA / "WordNet-LICENSE.txt").write_text(
            "\n".join(line.rstrip() for line in license_text.splitlines()).rstrip()
            + "\n",
            encoding="ascii",
            newline="\n",
        )
    print(len(rows), len(links), report["test"])


if __name__ == "__main__":
    main()
