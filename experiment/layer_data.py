"""Local public survey readers. No participant-level data in the repository."""

import csv
import hashlib
import io
import zipfile

import numpy as np

from experiment.human_data import INTERESTS, RAW
from experiment.preference_data import ROOT

DATA = ROOT / "data/layers"
MENU = [
    "edible insects served on a dietitian's recommendation",
    "an insect dish offered for its high nutritional value",
    "insect food produced with less environmental impact than meat",
    "ground insects mixed into a familiar favorite dish",
    "whole edible insects served as a snack",
    "edible insects sold at every shop",
    "an insect dish prepared under certified hygienic conditions",
    "an inexpensive serving of cooked insects",
    "edible insects shared by close friends around the table",
    "a traditional insect delicacy in a country being visited",
    "a dish of insects substituted for meat",
]
FOOD_FEATURES = ("novelty_seeking", "threat_sensitivity")
INTEREST_FEATURES = ("reactivity", "patience", "pride", *FOOD_FEATURES)
CHECKSUMS = {
    "menu": "b6807024d4bd58ae1f7d49a4401ecd9abb0bfa26d98bddcee85dffaf7e42d9b1",
    "beer": "32e485fcbc458d4ec5c203373e054e2fad096721fb17988087f1f4ecd539d7e6",
}


def source(name):
    with zipfile.ZipFile(RAW / f"{name}.zip") as z:
        content = z.read(next(k for k in z.namelist() if k.endswith(".xlsx")))
    if hashlib.sha256(content).hexdigest() != CHECKSUMS[name]:
        raise ValueError(f"{name}: unexpected survey version")
    return io.BytesIO(content)


def interests():
    with zipfile.ZipFile(RAW / "young.zip") as z:
        rows = csv.reader(io.StringIO(z.read("responses.csv").decode("utf-8")))
        labels = next(rows)
        assert labels[109:112] == ["Waiting", "New environment", "Mood swings"]
        values = np.array(
            [
                [
                    float(x) if x else np.nan
                    for x in row[:73] + [row[i] for i in [111, 118, 109, 114, 110]]
                ]
                for row in rows
            ]
        )
    z = (values - 1) / 4
    x = np.column_stack(
        [z[:, 73:75].mean(axis=1), z[:, 75:78], z[:, [63, 64, 65, 66, 72]].mean(axis=1)]
    )
    y = 2 * z[:, [0, *range(2, 63)]] - 1
    return INTEREST_FEATURES, INTERESTS, x, y


def menu(*, naive=False):
    import openpyxl

    book = openpyxl.load_workbook(source("menu"), data_only=True, read_only=True)
    records = book["Data set"].iter_rows(min_row=3, values_only=True)
    a = np.array(
        [
            [row[13], row[16], *row[54:65]]
            for row in records
            if not naive or row[2] == "no"
        ],
        dtype=float,
    )
    book.close()
    assert a.shape == (1372 if naive else 1905, 13) and np.all((1 <= a) & (a <= 5))
    return FOOD_FEATURES, MENU, (a[:, :2] - 1) / 4, (a[:, 2:] - 3) / 2


def drinks(strict=False):
    import pandas as pd

    # This release has a Stata header despite the name of the file inside the ZIP.
    names = ["New_foods", "Afraid"]
    frame = pd.read_stata(
        source("beer"),
        convert_categoricals=False,
        columns=["ID", "products", "Pref", *names],
    )
    grouped = frame.groupby("ID")
    assert (grouped[names].nunique() == 1).all().all()
    table = frame.pivot(index="ID", columns="products", values="Pref")
    assert table.shape == (389, 9) and not table.isna().any().any()
    if strict:
        table = table.loc[table.nunique(axis=1) == 9]
    x = grouped[names].first().loc[table.index].to_numpy(dtype=float)
    # Magnitude and ordering metrics are invariant to reversing the entire rank scale.
    return (
        FOOD_FEATURES,
        [f"code {k}" for k in table.columns],
        (x - 1) / 6,
        (5 - table.to_numpy(dtype=float)) / 4,
    )
