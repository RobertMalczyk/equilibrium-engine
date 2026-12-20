"""Learn per-anchor intercepts and trait slopes from paired judgments, offline."""

from __future__ import annotations

import argparse
import json
import math

import numpy as np

from experiment.preference_data import (
    FIT,
    KNOWN,
    ROOT,
    TRAITS,
    VIEW_FIT,
    read_split,
    traits,
)

TAUS = (0.035, 0.07, 0.14)
PENALTIES = (0.01, 0.1, 1.0)
PERSONAL_PENALTIES = (*PENALTIES, 10.0)


def weights(index, pairs, basis, tau):
    """Match the engine's kernel including the neutral share. First axis is pair."""
    x = np.array([[index.vectors[a], index.vectors[b]] for a, b in pairs])
    mass = np.exp((np.clip(x @ basis.T, -1, 1) - 1) / tau)
    return mass / (mass.sum(axis=2, keepdims=True) + math.exp((0.25 - 1) / tau))


def fit_shared(differences, y, penalty):
    """Each training scene has one vote per known profile."""
    gram = differences @ differences.T
    return differences.T @ np.linalg.solve(
        gram + penalty * np.eye(len(gram)), y.mean(axis=1)
    )


def fit_interactions(differences, centered, y, penalty):
    """Dual ridge for the feature outer product (option difference x trait deviation).

    The Gram matrix has only (pairs x training profiles) rows. Coefficients
    at deployment have one row per anchor, one column per trait.
    """
    residuals = y - y.mean(axis=1, keepdims=True)
    gram = np.kron(differences @ differences.T, centered @ centered.T)
    dual = np.linalg.solve(gram + penalty * np.eye(len(gram)), residuals.ravel())
    return differences.T @ dual.reshape(y.shape) @ centered


def validation_loss(differences, y, anchor_values):
    margin = differences @ np.clip(anchor_values, -1, 1)
    return float(np.mean(((np.clip(margin, -1, 1) - y) / 2) ** 2))


def export(bank, tau, penalty, slope_penalty, base, slopes, mean, loss, learning):
    def row(values):
        return {
            name: round(float(v), 12) for name, v in zip(TRAITS, values, strict=True)
        }

    return {
        "encoder": [bank.model, bank.revision, bank.dimensions],
        "tau": tau,
        "w0": math.exp((0.25 - 1) / tau),
        "learning": learning,
        "shared_penalty": penalty,
        "trait_penalty": slope_penalty,
        "validation_brier": round(loss, 9),
        "mean": row(mean) if slopes is not None else {},
        "anchors": {
            k: {
                "shared": round(float(base[i]), 12),
                "slopes": row(slopes[i]) if slopes is not None else {},
            }
            for i, k in enumerate(bank.catalog["memories"])
        },
    }


def fit(views=False):
    learning = json.loads(
        (ROOT / "experiment/trajectory_fit.json").read_text(encoding="utf-8")
    )["model"]["learning"]["field"]
    return fit_fields(
        read_split("train", KNOWN, views),
        read_split("validation", KNOWN, views),
        {name: traits(name) for name in KNOWN},
        learning,
    )


def fit_fields(training, validation, profiles, learning):
    """Train on custom, fully observed panels in the same format as read_split.

    Both inputs are (SemanticIndex, ordered pairs of keys, matrix of signed
    votes). Columns follow the insertion order of profiles. No test argument.
    """
    bank, pairs, votes = training
    valid, checks, check_votes = validation
    if set(bank.vectors) & set(valid.vectors):
        raise ValueError("overlapping partitions")
    if (bank.model, bank.revision, bank.dimensions) != (
        valid.model,
        valid.revision,
        valid.dimensions,
    ):
        raise ValueError("incompatible encoders")
    if set(bank.catalog["memories"]) != set(bank.vectors) or not bank.vectors:
        raise ValueError("expected a memory-only training index")
    if len(profiles) < 2:
        raise ValueError("need at least two profiles for individual differences")
    for partition, comparisons, labels in (training, validation):
        if not comparisons or any(
            a == b or a not in partition.vectors or b not in partition.vectors
            for a, b in comparisons
        ):
            raise ValueError("invalid or empty comparison set")
        if (
            np.shape(labels) != (len(comparisons), len(profiles))
            or not np.isin(labels, (-1, 1)).all()
        ):
            raise ValueError("expected a full matrix of signed votes in profile order")
    basis = np.array([bank.vectors[k] for k in bank.catalog["memories"]])
    y = np.asarray(votes)
    target = np.asarray(check_votes)
    profile = np.array([[p[k] for k in TRAITS] for p in profiles.values()], dtype=float)
    if not ((profile >= 0) & (profile <= 1)).all():
        raise ValueError("traits must be in [0,1]")
    mean = profile.mean(axis=0)
    z = profile - mean
    winners = {}
    grid = []
    for tau in TAUS:
        train = weights(bank, pairs, basis, tau)
        val = weights(valid, checks, basis, tau)
        x = train[:, 0] - train[:, 1]
        d = val[:, 0] - val[:, 1]
        corrections = {None: None}
        for lam in PERSONAL_PENALTIES:
            corrections[lam] = fit_interactions(x, z, y, lam)
        for penalty in PENALTIES:
            base = fit_shared(x, y, penalty)
            for lam, slopes in corrections.items():
                values = (
                    base[:, None] if slopes is None else base[:, None] + slopes @ z.T
                )
                loss = validation_loss(d, target, values)
                kind = "shared" if slopes is None else "personal"
                grid.append([tau, penalty, lam, round(loss, 9)])
                if kind not in winners or loss < winners[kind][0]:
                    winners[kind] = (
                        loss,
                        export(
                            bank, tau, penalty, lam, base, slopes, mean, loss, learning
                        ),
                    )
    return {
        "training_profiles": list(profiles),
        "grid_tau_common_traits_brier": grid,
        **{name: model for name, (_, model) in winners.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--views", action="store_true")
    args = parser.parse_args()
    result = fit(args.views)
    output = VIEW_FIT if args.views else FIT
    output.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for mode in ("shared", "personal"):
        print(
            mode,
            {k: v for k, v in result[mode].items() if k not in ("anchors", "mean")},
        )
