"""Learn and compile the initial field offline. No NumPy dependency in engine."""

from itertools import product

import numpy as np


def vectors(index, labels):
    return np.asarray([index.vectors[k] for k in labels])


def rmse(a, b):
    return float(np.sqrt(np.mean(np.square(a - b))))


def condition(model, known):
    """Posterior preferences given a handful of ratings in the native [-1,1] scale."""
    mu = np.array(model["mean"])
    if not known:
        return mu
    keys = [model["items"].index(name) for name in known]
    if any(
        isinstance(v, bool) or not isinstance(v, (int, float, np.number))
        for v in known.values()
    ):
        raise ValueError("invalid rating")
    answer = np.array(list(known.values()), dtype=float)
    if not np.all(np.abs(answer) <= 1):
        raise ValueError("invalid rating")
    cov = np.asarray(model["covariance"])
    gram = cov[np.ix_(keys, keys)] + model["ridge"] * np.eye(len(keys))
    return np.clip(mu + cov[:, keys] @ np.linalg.solve(gram, answer - mu[keys]), -1, 1)


def text_weights(similarity, temperature):
    weights = np.exp(
        (similarity - similarity.max(axis=-1, keepdims=True)) / temperature
    )
    return weights / weights.sum(axis=-1, keepdims=True)


def split(data):
    n = len(data)
    return np.split(
        np.random.default_rng(731).permutation(data), [int(0.7 * n), int(0.85 * n)]
    )


def probes(rows, seed):
    rng = np.random.default_rng(seed)
    trials = {n: [] for n in (1, 5, 12)}
    for row in rows:
        active = rng.permutation(np.flatnonzero(np.isfinite(row)))
        for n in trials:
            if len(active) > n:
                trials[n].append((active[:n], active[n:], row))
    return trials


def evaluate(model, trials, cos, kind):
    scores = {}
    mu = np.asarray(model["mean"])
    for n, subset in trials.items():
        errors = []
        for shown, hidden, row in subset:
            if kind == "latent":
                predicted = condition(
                    model, {model["items"][j]: row[j] for j in shown}
                )[hidden]
            else:
                residual = row[shown] - mu[shown]
                if kind == "mean":
                    update = 0
                elif kind == "bias":
                    update = residual.sum() / (n + model["shrink"])
                elif kind == "text":
                    update = (
                        text_weights(cos[np.ix_(hidden, shown)], model["temperature"])
                        @ residual
                    )
                    update *= n / (n + model["shrink"])
                else:
                    raise ValueError(kind)
                predicted = np.clip(mu[hidden] + update, -1, 1)
            errors.extend(predicted - row[hidden])
        scores[str(n)] = {"rmse": rmse(np.asarray(errors), 0), "hidden": len(errors)}
    return scores


def single_hint(model, rows, hint, targets):
    mu = np.asarray(model["mean"])
    result = {}
    for j in targets:
        paired = rows[np.isfinite(rows[:, hint] + rows[:, j])]
        pred = np.array(
            [condition(model, {model["items"][hint]: row[hint]})[j] for row in paired]
        )
        result[model["items"][j]] = {
            "n": len(pred),
            "mean": float(mu[j]),
            "low": float(condition(model, {model["items"][hint]: -1})[j]),
            "high": float(condition(model, {model["items"][hint]: 1})[j]),
            "mean_rmse": rmse(paired[:, j], mu[j]),
            "pred_rmse": rmse(paired[:, j], pred),
        }
    return result


def paired_gain(model, trials, seed):
    """Bootstrap whole people. Each row contributes its sum of squared errors."""
    rng = np.random.default_rng(seed)
    mu = np.asarray(model["mean"])
    result = {}
    for n, subset in trials.items():
        rows = []
        for shown, hidden, row in subset:
            p = condition(model, {model["items"][j]: row[j] for j in shown})
            rows.append(
                [
                    len(hidden),
                    np.square(row[hidden] - mu[hidden]).sum(),
                    np.square(row[hidden] - p[hidden]).sum(),
                ]
            )
        counts, base, fit = (
            np.array(rows)[rng.integers(len(rows), size=(2000, len(rows)))]
            .sum(axis=1)
            .T
        )
        gain = np.sqrt(base / counts) - np.sqrt(fit / counts)
        result[str(n)] = np.quantile(gain, [0.025, 0.975]).tolist()
    return result


def cold_items(mu, cos, valid, test, temperatures):
    """Nested leave-one-item-out. Even bandwidth selection excludes that item."""
    truth = np.nanmean(test, axis=0)
    val = np.nanmean(valid, axis=0)
    guesses = []
    for i in range(len(mu)):
        bank = np.flatnonzero(np.arange(len(mu)) != i)
        sims = cos[np.ix_(bank, bank)]
        np.fill_diagonal(sims, -np.inf)
        t = min(
            temperatures,
            key=lambda t: rmse(text_weights(sims, t) @ mu[bank], val[bank]),
        )
        guesses.append(text_weights(cos[i, bank], t) @ mu[bank])
    return {
        "text_rmse": rmse(np.array(guesses), truth),
        "mean_rmse": rmse((mu.sum() - mu) / (len(mu) - 1), truth),
    }


def population(data, items, index):
    train, valid, test = split(data)
    x = vectors(index, items)
    cos = x @ x.T
    valid_trials = probes(valid, 732)
    mu = np.nanmean(train, axis=0)
    # Missing training ratings contribute zero residual, never a fake dislike.
    centered = np.nan_to_num(train - mu)
    eig, basis = np.linalg.eigh(centered.T @ centered / (len(train) - 1))
    base = {"mean": mu.tolist(), "items": items}
    candidates = {"mean": [base], "bias": [], "text": [], "latent": []}
    for shrink in (0, 1, 3, 10, 30):
        candidates["bias"].append(dict(base, shrink=shrink))
        for t in (0.04, 0.1, 0.25, 0.5):
            candidates["text"].append(dict(base, shrink=shrink, temperature=t))
    for rank in [2, 4, 8, 16, len(items)]:
        vec = basis[:, -rank:] * np.sqrt(eig[-rank:].clip(min=0))
        for ridge in (0.015, 0.05, 0.15, 0.4, 1):
            candidates["latent"].append(
                dict(base, rank=rank, ridge=ridge, covariance=(vec @ vec.T).tolist())
            )

    def loss(model, kind):
        results = evaluate(model, valid_trials, cos, kind)
        return np.mean([r["rmse"] for r in results.values()])

    winners = {k: min(pool, key=lambda p: loss(p, k)) for k, pool in candidates.items()}
    model = winners["latent"]
    trials = probes(test, 733)
    report = {
        "people": [len(train), len(valid), len(test)],
        "rated": int(np.isfinite(data).sum()),
        "parameters": {
            k: {
                key: v
                for key, v in m.items()
                if key not in ("mean", "items", "covariance")
            }
            for k, m in winners.items()
        },
        "validation": {k: float(loss(m, k)) for k, m in winners.items()},
        "test": {k: evaluate(m, trials, cos, k) for k, m in winners.items()},
    }

    # Exclude an entire item from both the text neighbours and the global mean.
    # This task consumes no personal hints, hence cannot see its covariance row.
    def unseen(rows, t):
        sims = cos.copy()
        np.fill_diagonal(sims, -np.inf)
        predicted = text_weights(sims, t) @ mu
        actual = np.nanmean(rows, axis=0)
        return {
            "mean_rmse": rmse((mu.sum() - mu) / (len(mu) - 1), actual),
            "text_rmse": rmse(predicted, actual),
        }

    model["temperature"] = min(
        (0.03, 0.06, 0.12, 0.25, 0.5, 1.0), key=lambda t: unseen(valid, t)["text_rmse"]
    )
    report["unseen_item"] = cold_items(
        mu, cos, valid, test, (0.03, 0.06, 0.12, 0.25, 0.5, 1.0)
    )
    report["gain_ci95"] = paired_gain(model, trials, 734)
    hint, targets = (49, [0, 1, 50]) if "dancing" in items else (0, [1, 2, 3, 4, 5, 17])
    report["hint"] = {items[hint]: single_hint(model, test, hint, targets)}
    return model, report


def operator(bank, bandwidth, ridge):
    """Coefficients of a kernel ridge fit with an unpenalized intercept."""
    k = np.exp((bank @ bank.T - 1) * bandwidth)
    inv = np.linalg.solve(k + ridge * np.eye(len(k)), np.eye(len(k)))
    intercept = inv.sum(axis=0) / inv.sum()
    return np.vstack([inv - np.outer(inv.sum(axis=1), intercept), intercept])


def features(bank, query, bandwidth):
    cross = np.exp((query @ bank.T - 1) * bandwidth)
    return np.column_stack([cross, np.ones(len(query))])


def project(bank, query, bandwidth, ridge):
    return features(bank, query, bandwidth) @ operator(bank, bandwidth, ridge)


def contextual(index, model, objects, cues):
    """Out-of-sample correction from two separate, unlabelled embedding spaces."""
    p = features(
        vectors(index, model["objects"]),
        vectors(index, objects),
        model["object_kernel"][0],
    )
    q = features(
        vectors(index, model["cues"]), vectors(index, cues), model["cue_kernel"][0]
    )
    return p @ np.asarray(model["weights"]) @ q.T


def sensory(groups, cues, index):
    # Four phrasings per training perception, one different phrasing per held split.
    y = np.repeat(list(groups["train"].values()), 4, axis=1)
    x = list(groups["train"])
    c = [s for row in cues for s in row[:4]]
    val = list(groups["validation"])
    truth = np.array(list(groups["validation"].values()))
    grid = list(product((0.1, 1, 3, 8, 20), (0.001, 0.03, 0.3, 2)))
    wp = {k: project(vectors(index, x), vectors(index, val), *k) for k in grid}
    wq = {
        k: project(vectors(index, c), vectors(index, [row[4] for row in cues]), *k)
        for k in grid
    }
    best = {}
    for (a, p), (b, q) in product(wp.items(), wq.items()):
        estimate = q @ y.mean(axis=0)
        for kind, fit in (
            ("cue", estimate),
            ("additive", (p @ y.mean(axis=1))[:, None] + estimate - y.mean()),
            ("interaction", p @ y @ q.T),
        ):
            error = rmse(fit, truth)
            if kind not in best or error < best[kind][0]:
                best[kind] = (error, a, b)
    selected = min(best, key=lambda k: best[k][0])
    test = list(groups["test"])
    new = [r[5] for r in cues]
    target = np.array(list(groups["test"].values()))
    # Rank contrasting pairs with exactly the same observation.
    high, low, i = np.where(
        np.rint(10 * (target[:, None, :] - target[None, :, :])) >= 6
    )
    report = {"selected": selected, "pairs": len(i), "models": {}}
    models = {}
    for kind, (error, a, b) in best.items():
        # Collapse training into one bilinear form. No targets needed at inference.
        left = operator(vectors(index, x), *a)
        right = operator(vectors(index, c), *b)
        weights = left @ y @ right.T
        if kind != "interaction":
            weights.fill(0)
            weights[-1, :] = right @ y.mean(axis=0)
            if kind == "additive":
                weights[:, -1] += left @ y.mean(axis=1)
                weights[-1, -1] -= y.mean()
        model = dict(
            kind=kind,
            objects=x,
            cues=c,
            weights=weights.tolist(),
            object_kernel=a,
            cue_kernel=b,
        )
        models[kind] = model
        estimated = contextual(index, model, val, [r[4] for r in cues])
        assert abs(rmse(estimated, truth) - error) < 1e-8
        pred = contextual(index, model, test, new)
        diff = pred[high, i] - pred[low, i]
        report["models"][kind] = dict(
            validation=error,
            test=rmse(pred, target),
            correct=int((diff > 1e-8).sum()),
            ties=int((abs(diff) <= 1e-8).sum()),
            object_kernel=a,
            cue_kernel=b,
        )
    return models[selected], report


def initial_scores(index, model, domain, known, objects, cues, *, kernel=None):
    """Compile the full Cartesian product. No outcome labels, hand-coded axes or item overrides."""
    if [index.model, index.revision] != model["encoder"]:
        raise ValueError("incompatible encoder")
    bank = model["population"][domain]
    if kernel is not None:
        if len(known) != 5:
            raise ValueError("the new-item projection was calibrated for five hints")
        bank = dict(bank, ridge=0.1)
    personal = condition(bank, known)
    x = vectors(index, bank["items"])
    query = vectors(index, objects)
    similarities = query @ x.T
    weights = (
        text_weights(similarities, bank["temperature"])
        if kernel is None
        else project(x, query, *kernel)
    )
    # Exact stimulus vectors are points on the learned population surface.
    # This still predicts unseen personal answers on those points.
    matches = similarities > 1 - 1e-10
    present = matches.any(axis=1)
    weights[present] = matches[present] / matches[present].sum(axis=1, keepdims=True)
    mean = (weights @ personal).clip(-1, 1)
    if not cues:
        return mean, np.empty((len(objects), 0))
    shift = contextual(index, model["sensory"], objects, cues)
    return mean, np.clip(mean[:, None] + shift, -1, 1)
