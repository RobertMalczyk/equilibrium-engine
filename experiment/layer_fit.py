"""Fit population-centered responses. Keep participant splits and paired diagnostics."""

import json
from itertools import combinations

import numpy as np

from engine.disposition import project
from engine.semantic import load_index
from experiment.human_fit import MODEL as INITIAL
from experiment.layer_data import DATA, drinks, interests, menu
from experiment.layer_world import INDEX
from experiment.population import condition, probes

MODEL = DATA / "model.json"
REPORT = DATA / "fit.json"
GRID = (0.001, 0.01, 0.1, 1, 10)


def sample(x, y):
    # Same row order and split as the original population experiments.
    indices = np.random.default_rng(731).permutation(len(x))
    return [
        (x[i], y[i]) for i in np.split(indices, [int(0.7 * len(x)), int(0.85 * len(x))])
    ]


def rmse(a, b):
    return float(np.sqrt(np.nanmean((a - b) ** 2)))


def ridge(x, y, penalty):
    # Each item's design excludes missing answers independently.
    weights = []
    for response in y.T:
        mask = np.isfinite(response)
        a = x[mask]
        w = np.linalg.solve(
            a.T @ a + np.eye(x.shape[1]) * len(a) * penalty, a.T @ response[mask]
        )
        weights.append(w)
    return np.array(weights)


def pairs(y, pred):
    a, b = np.array(list(combinations(range(y.shape[1]), 2))).T
    target = y[:, a] - y[:, b]
    change = pred[:, a] - pred[:, b]
    keep = np.isfinite(target) & (target != 0)
    scores = ((change * target > 0) + 0.5 * (change == 0)) * keep
    return np.column_stack([scores.sum(axis=1), keep.sum(axis=1)])


def metrics(y, pred):
    matched = pairs(y, pred)
    return dict(
        rmse=rmse(y, pred), order=float(matched[:, 0].sum() / matched[:, 1].sum())
    )


def uncertainty(y, reference, fitted):
    # Resample whole people, using the same indices for both predictors.
    def terms(p):
        return np.column_stack(
            [np.nansum((p - y) ** 2, axis=1), np.isfinite(y).sum(axis=1), pairs(y, p)]
        )

    samples = np.random.default_rng(145).integers(len(y), size=(2000, len(y)))

    def measures(p):
        err, n, correct, count = terms(p)[samples].sum(axis=1).T
        return np.column_stack([-np.sqrt(err / n), correct / count])

    interval = np.quantile(
        measures(fitted) - measures(reference), [0.025, 0.975], axis=0
    )
    return {"rmse_drop": interval[:, 0].tolist(), "order_gain": interval[:, 1].tolist()}


def known_answers(yhat, y):
    bank = json.loads(INITIAL.read_text())["population"]["interests"]
    result = {}
    for n, subset in probes(y, 733).items():
        errors = [[], []]
        for j, (shown, hidden, row) in enumerate(subset):
            assert np.isfinite(y[j]).sum() > n
            hints = {bank["items"][i]: row[i] for i in shown}
            for h, baseline in enumerate((bank, dict(bank, mean=yhat[j].tolist()))):
                guess = condition(baseline, hints)
                errors[h].extend(guess[hidden] - row[hidden])
        result[str(n)] = [rmse(np.array(e), 0) for e in errors]
    return result


def fit(dataset, with_hints=False):
    features, items, x, y = dataset
    train, valid, test = sample(x, y)
    center = np.nanmean(train[0], axis=0)
    mu = np.nanmean(train[1], axis=0)
    if with_hints:
        previous = json.loads(INITIAL.read_text())["population"]["interests"]
        np.testing.assert_allclose(mu, previous["mean"], atol=1e-12)

    def design(rows):
        return np.nan_to_num(rows - center)

    def predict(rows, w):
        return np.clip(mu + design(rows) @ w.T, -1, 1)

    def select(shared=False):
        loss = {}
        cache = {}
        for penalty in GRID:
            w = ridge(design(train[0]), train[1] - mu, penalty)
            if shared:
                w[:] = w.mean(axis=0)
            cache[penalty] = w
            loss[penalty] = rmse(valid[1], predict(valid[0], w))
        best = min(loss, key=loss.get)
        return best, cache[best], loss[best]

    best, w, loss = select()
    baseline, constant, _ = select(True)
    tx, ty = test
    estimates = {
        "mean": np.broadcast_to(mu, ty.shape),
        "global": predict(tx, constant),
        "traits": predict(tx, w),
        "shuffled": predict(np.random.default_rng(921).permutation(tx), w),
    }
    model = dict(
        items=items,
        features=features,
        mean=mu.tolist(),
        center=center.tolist(),
        slopes=w.tolist(),
        penalty=best,
    )
    report = dict(
        people=[len(z[0]) for z in (train, valid, test)],
        responses=int(np.isfinite(y).sum()),
        missing_features=int(np.isnan(x).sum()),
        validation=loss,
        global_penalty=baseline,
        test={k: metrics(ty, p) for k, p in estimates.items()},
        ci95={
            k: uncertainty(ty, estimates[k], estimates["traits"])
            for k in ("mean", "global")
        },
    )
    report["drop_one"] = {}
    for j, key in enumerate(features):
        # Contribution conditional on other proxies. Refit without the column.
        projected = train[0].copy()
        projected[:, j] = center[j]
        subset = ridge(design(projected), train[1] - mu, best)
        report["drop_one"][key] = (
            rmse(ty, predict(tx, subset)) - report["test"]["traits"]["rmse"]
        )
    if with_hints:
        report["plus_hints"] = known_answers(estimates["traits"], ty)
    return model, report


def unseen(dataset):
    """Hide all answers to one item, even when choosing regularization."""
    features, items, x, y = dataset
    train, valid, test = sample(x, y)
    idx = load_index(INDEX)
    center = np.nanmean(train[0], axis=0)
    a, b, c = [np.nan_to_num(data[0] - center) for data in (train, valid, test)]
    mu = np.nanmean(train[1], axis=0)
    # Each item's fit is independent. A held component is excluded from
    # validation scores and removed before any cross-item projection.
    by_penalty = {p: ridge(a, train[1] - mu, p) for p in GRID}
    guesses = np.empty_like(test[1])
    start = np.empty_like(guesses)
    flat = np.empty_like(guesses)
    for j, item in enumerate(items):
        kept = [k for k in range(len(items)) if k != j]

        def loss(p):
            estimate = (mu[kept] + b @ by_penalty[p][kept].T).clip(-1, 1)
            return rmse(estimate, valid[1][:, kept])

        best = min(GRID, key=loss)
        bank = dict(
            features=features,
            mean=mu[kept].tolist(),
            items=[items[k] for k in kept],
            slopes=by_penalty[best][kept].tolist(),
            center=center.tolist(),
        )
        surface = project(bank, idx, {item: item})
        flat[:, j] = mu[kept].mean()
        start[:, j] = surface["mean"][0]
        guesses[:, j] = (start[:, j] + c @ surface["slopes"][0]).clip(-1, 1)
    return dict(
        flat=rmse(test[1], flat),
        embedding=rmse(test[1], start),
        personality=rmse(test[1], guesses),
        ci95=uncertainty(test[1], start, guesses)["rmse_drop"],
    )


def train_models():
    models, results = {}, {}
    for k, data in (
        ("interests", interests()),
        ("menu", menu()),
        ("menu_first", menu(naive=True)),
        ("drinks", drinks()),
        ("complete_drinks", drinks(True)),
    ):
        model, results[k] = fit(data, k == "interests")
        if k in ("interests", "menu"):
            models[k] = model
            results[k]["unseen"] = unseen(data)
    return models, results


if __name__ == "__main__":
    models, results = train_models()
    for path, body in ((MODEL, models), (REPORT, results)):
        path.write_text(
            json.dumps(body, allow_nan=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    for k, v in results.items():
        print(k, v)
