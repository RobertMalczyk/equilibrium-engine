"""Simultaneously hold out people and whole topics. Exploratory, not used for fitting."""

import json

import numpy as np

from engine.semantic import load_index
from experiment.human_data import CATALOGS, DATA, INDEX, ratings
from experiment.population import project, split, text_weights, vectors

OUTPUT = DATA / "unseen.json"


def topic_fold(train, people, items, hold, seed):
    """Five random hints per person from retained items. The held columns are absent."""
    rng = np.random.default_rng(seed)
    retained = np.setdiff1d(np.arange(len(items)), hold)
    fitted = train[:, retained]
    mu = np.nanmean(fitted, axis=0)
    centered = np.nan_to_num(fitted - mu)
    cov = centered.T @ centered / (len(fitted) - 1)
    x = items[retained]
    # Precompute predictions for every retained item for each profile.
    profiles = []
    for row in people[:, retained]:
        observed = rng.permutation(np.flatnonzero(np.isfinite(row)))[:5]
        if len(observed) < 5:
            raise ValueError("insufficient hints")
        gram = cov[np.ix_(observed, observed)] + np.eye(5) * 0.1
        z = np.linalg.solve(gram, row[observed] - mu[observed])
        profiles.append((mu + cov[:, observed] @ z).clip(-1, 1))
    profiles = np.array(profiles)
    mappings = {"global": np.full((len(hold), len(x)), 1 / len(x))}
    for t in (0.05, 0.15, 0.4):
        mappings[f"cos_{t}"] = text_weights(items[hold] @ x.T, t)
    for bw in (0.2, 2, 8):
        for penalty in (0.01, 0.2, 2):
            mappings[f"ridge_{bw}_{penalty}"] = project(x, items[hold], bw, penalty)
    estimates = {"overall": np.full((len(people), len(hold)), mu.mean())}
    estimates.update({k: (profiles @ w.T).clip(-1, 1) for k, w in mappings.items()})
    return {k: (v - people[:, hold]).ravel() ** 2 for k, v in estimates.items()}


def scores(parts):
    return {
        k: float(np.sqrt(np.nanmean(np.concatenate([p[k] for p in parts]))))
        for k in parts[0]
    }


def benchmark(data, x):
    train, val, test = split(data)
    blocks = np.array_split(np.random.default_rng(411).permutation(len(x)), 5)
    results = []
    for i, hold in enumerate(blocks):
        fit = np.setdiff1d(np.arange(len(x)), hold)
        inner = np.array_split(np.random.default_rng(512 + i).permutation(len(fit)), 4)
        scores_val = scores(
            [
                topic_fold(train[:, fit], val[:, fit], x[fit], h, 612 + j)
                for j, h in enumerate(inner)
            ]
        )
        errors = topic_fold(train, test, x, hold, 830 + i)
        record = {"overall": errors["overall"], "global": errors["global"]}
        for prefix in ("cos", "ridge"):
            best = min(
                (k for k in scores_val if k.startswith(prefix)), key=scores_val.get
            )
            record[prefix] = errors[best]
        results.append(record)
    # Optional candidate for deployment, fitted with no test ratings.
    validation = scores(
        [topic_fold(train, val, x, h, 940 + i) for i, h in enumerate(blocks)]
    )
    key = min((k for k in validation if k.startswith("ridge_")), key=validation.get)
    return dict(
        rmse=scores(results),
        per_fold=[scores([r]) for r in results],
        kernel=[float(v) for v in key.split("_")[1:]],
    )


if __name__ == "__main__":
    index = load_index(INDEX)
    result = {
        k: benchmark(data, vectors(index, CATALOGS[k])) for k, data in ratings().items()
    }
    OUTPUT.write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for k, v in result.items():
        print(k, v["rmse"])
