"""Cross-writer transfer pilot for real diary and letter entries. No model downloads."""

from __future__ import annotations

import json
from itertools import permutations
from pathlib import Path
from statistics import fmean

from experiment.diary_data import PREFIX, load
from experiment.diary_model import (
    TEMPERATURES,
    field,
    live_replay,
    personalize,
    select_temperature,
)

REPORT = Path(__file__).with_name("diary_results.json")
MODELS = ("rate", "rate_prefix", "shared", "offset", "personal")


def split(rows):
    past = [r for r in rows if r.kind == "appraisal"][:PREFIX]
    return past, [r for r in rows if r.day > past[-1].day]


def training_pool(diaries, held):
    return {
        name: {r.key: r.sign for r in rows if r.kind == "appraisal"}
        for name, rows in diaries.items()
        if name != held
    }


def fit_at_temperature(index, train, past, tau):
    shared = field(
        index, {k: v for rows in train.values() for k, v in rows.items()}, tau
    )
    prefix = {r.key: r.sign for r in past}
    return personalize(index, shared, prefix)


def fit_writer(index, diaries, held):
    """The outer writer is never used for shared training or model selection."""
    train = training_pool(diaries, held)
    tau, losses = select_temperature(index, train)
    past, _ = split(diaries[held])
    return fit_at_temperature(index, train, past, tau), losses


def permuted_profiles(index, shared, past):
    """Keep the five cues and positivity rate fixed. Include the true assignment."""
    for signs in sorted(set(permutations(r.sign for r in past))):
        prefix = {r.key: sign for r, sign in zip(past, signs, strict=True)}
        yield personalize(index, shared, prefix)


def forecast(model, controls, row):
    scores = model.predict(row.key)
    shuffled = [c.predict(row.key)["personal"] for c in controls]
    return {
        "date": row.day.isoformat(),
        "key": row.key,
        "kind": row.kind,
        "sign": row.sign,
        "scores": {k: round(p, 10) for k, p in scores.items()},
        "shuffled_loss": round(fmean((p - row.positive) ** 2 for p in shuffled), 10),
    }


def score_model(rows, model):
    losses = [(r["scores"][model] - int(r["sign"] > 0)) ** 2 for r in rows]
    correct = [r for r in rows if (r["scores"][model] > 0.5) == (r["sign"] > 0)]
    return {
        "brier": round(fmean(losses), 8),
        "correct": len(correct),
        "positive_correct": sum(r["sign"] > 0 for r in correct),
        "negative_correct": sum(r["sign"] < 0 for r in correct),
        "positive_predictions": sum(r["scores"][model] > 0.5 for r in rows),
    }


def stats(rows):
    return {
        "n": len(rows),
        "positive": sum(r["sign"] > 0 for r in rows),
        "negative": sum(r["sign"] < 0 for r in rows),
        "models": {model: score_model(rows, model) for model in MODELS},
        "shuffled_brier": round(fmean(r["shuffled_loss"] for r in rows), 8),
    }


def ranking(groups):
    """Exploratory paired comparisons. Only compare responses by the same writer."""
    by_writer = {}
    for name, rows in groups.items():
        pairs = [
            (a["scores"], b["scores"])
            for a in rows
            if a["sign"] > 0
            for b in rows
            if b["sign"] < 0
        ]
        if not pairs:
            continue
        by_writer[name] = {
            "pairs": len(pairs),
            "auc": {
                m: round(
                    fmean((a[m] > b[m]) + 0.5 * (a[m] == b[m]) for a, b in pairs), 8
                )
                for m in MODELS
            },
        }
    return {
        "by_writer": by_writer,
        "macro_auc": {
            m: round(fmean(r["auc"][m] for r in by_writer.values()), 6)
            for m in MODELS
            if by_writer
        },
    }


def summarize(runs, kind):
    groups = {
        name: [r for r in run["predictions"] if r["kind"] == kind]
        for name, run in runs.items()
    }
    by_writer = {name: stats(group) for name, group in groups.items() if group}
    macro = {
        m: round(fmean(s["models"][m]["brier"] for s in by_writer.values()), 6)
        for m in MODELS
    }
    macro["shuffled"] = round(fmean(s["shuffled_brier"] for s in by_writer.values()), 6)
    live = {name: score_model(group, "live") for name, group in groups.items() if group}
    changes = [
        abs(r["scores"]["shared"] - r["scores"]["live"])
        for group in groups.values()
        for r in group
    ]
    return {
        "by_writer": by_writer,
        "macro_brier": macro,
        "pooled": stats([r for group in groups.values() for r in group]),
        "post_hoc_ranking": ranking(groups),
        "post_hoc_live": {
            "by_writer": live,
            "macro_brier": round(fmean(s["brier"] for s in live.values()), 6),
            "max_absolute_shift": round(max(changes), 6),
            "mean_absolute_shift": round(fmean(changes), 6),
            "negative_correct": sum(s["negative_correct"] for s in live.values()),
            "positive_correct": sum(s["positive_correct"] for s in live.values()),
        },
    }


def bandwidth_check(diaries, index):
    """Post hoc diagnostic on appraisal signs only. Never used to choose the fit."""
    result = {}
    for tau in TEMPERATURES:
        groups = {}
        for held, rows in diaries.items():
            past, later = split(rows)
            model = fit_at_temperature(index, training_pool(diaries, held), past, tau)
            groups[held] = [
                {"sign": r.sign, "scores": model.predict(r.key)}
                for r in later
                if r.kind == "appraisal"
            ]
        result[str(tau)] = {}
        for m in ("shared", "personal"):
            stats_by_writer = [score_model(group, m) for group in groups.values()]
            result[str(tau)][m] = {
                "macro_brier": round(fmean(s["brier"] for s in stats_by_writer), 6),
                "positive_correct": sum(s["positive_correct"] for s in stats_by_writer),
                "negative_correct": sum(s["negative_correct"] for s in stats_by_writer),
            }
    return result


def evaluate():
    diaries, index = load()
    runs = {}
    for held, rows in diaries.items():
        past, later = split(rows)
        model, validation = fit_writer(index, diaries, held)
        controls = list(permuted_profiles(index, model.shared, past))
        predictions = [forecast(model, controls, r) for r in later]
        live = live_replay(model.shared, past, later)
        for row in predictions:
            row["scores"]["live"] = round(live[row["key"]], 10)
        runs[held] = {
            "cutoff": past[-1].day.isoformat(),
            "prior_positive": sum(r.positive for r in past),
            "training_size": len(model.shared.anchors),
            "validation": {str(t): round(loss, 8) for t, loss in validation.items()},
            "tau": model.shared.tau,
            "offset": round(model.offset, 8),
            "permutations": len(controls),
            "predictions": predictions,
        }
    return {
        "prefix": PREFIX,
        "n": sum(len(r) for r in diaries.values()),
        "appraisal": summarize(runs, "appraisal"),
        "choice": summarize(runs, "choice"),
        "runs": runs,
        "post_hoc_bandwidth": bandwidth_check(diaries, index),
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for kind in ("appraisal", "choice"):
        summary = result[kind]
        print(kind, summary["pooled"]["n"], "macro Brier", summary["macro_brier"])
        print("Exploratory macro AUC", summary["post_hoc_ranking"]["macro_auc"])
        print("Exploratory live Brier", summary["post_hoc_live"]["macro_brier"])
        for name, group in summary["by_writer"].items():
            print(
                f"{name:12} {group['n']:2}",
                *(f"{group['models'][m]['brier']:.3f}" for m in MODELS),
            )
    print("Fixed temperatures (exploratory)", result["post_hoc_bandwidth"])
    print(REPORT)
