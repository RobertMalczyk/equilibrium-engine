"""Read the two public surveys locally. Never export participant rows."""

import csv
import hashlib
import io
import zipfile

from experiment.build_semantic import local_encoder, write_index
from experiment.preference_data import ROOT

DATA = ROOT / "data/human"
RAW = ROOT / "build/human"
INDEX = DATA / "stimuli.minilm.json"
FOODS = (
    "beef steak|roast lamb|pork ham and bacon|roast chicken|duck meat|turkey meat|"
    "fish and seafood|eggs|beans and lentils|soy and tofu|nuts and seeds|plant milk|"
    "tomato|green leafy vegetables|broccoli|carrot|sweet peppers|cabbage|Brussels sprouts|"
    "mushrooms|potatoes|bread|crackers and biscuits|breakfast cereals|rice|pasta and noodles"
).split("|")
INTERESTS = (
    "listening to music|dance disco and funk music|folk music|country music|classical music|"
    "musicals|pop music|rock music|heavy metal music|punk music|hip hop and rap|reggae and ska|"
    "swing and jazz|rock and roll|alternative music|Latin music|techno and trance|opera|"
    "watching movies|horror movies|thriller movies|comedy movies|romantic movies|"
    "science fiction movies|war films|fairy tales|cartoons|documentary films|western films|"
    "action movies|history|psychology|politics|mathematics|physics|the internet|"
    "computer hardware and software|economics and management|biology|chemistry|reading poetry|"
    "geography|foreign languages|medicine|law|cars|art exhibitions|religion|outdoor activities|"
    "dancing|playing musical instruments|writing poetry|recreational sports|competitive sports|"
    "gardening|celebrity lifestyle|shopping|science and technology|theatre|"
    "socializing with friends|adrenaline sports|pets"
).split("|")
CATALOGS = {"interests": INTERESTS, "food": FOODS}


def ratings():
    import numpy as np
    import openpyxl

    with zipfile.ZipFile(RAW / "young.zip") as z:
        records = csv.reader(io.StringIO(z.read("responses.csv").decode("utf-8")))
        columns = next(records)
        assert columns[50] == "Dancing" and columns[62] == "Pets"
        interests = [
            [(int(v) - 3) / 2 if v else np.nan for v in [row[0], *row[2:63]]]
            for row in records
        ]
    with zipfile.ZipFile(RAW / "food.zip") as z:
        content = z.read(next(x for x in z.namelist() if x.endswith(".xlsx")))
    if hashlib.sha256(content).hexdigest() != (
        "29c142b07896ec4f720b33e409fbbca9b9849615aa56d19dbc569658ddfddb9b"
    ):
        raise ValueError("unexpected revision of the food survey")
    scale = {"Neither like nor dislike": 0}
    for i, word in enumerate(("slightly", "moderately", "very much", "extremely"), 1):
        scale["Like " + word] = i / 4
        scale["Dislike " + word] = -i / 4
    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    food = [
        [scale[v] for v in row[78:104]]
        for row in book.active.iter_rows(min_row=3, values_only=True)
        if row[77] == "Ball" and all(row[78:104])
    ]
    book.close()
    tables = {"interests": np.array(interests), "food": np.array(food)}
    for name, a in tables.items():
        assert a.shape[1] == len(CATALOGS[name]) and np.nanmax(abs(a)) <= 1
    return tables


def stimuli():
    groups = {}
    for line in (DATA / "situations.txt").read_text(encoding="utf-8").splitlines():
        if "|" not in line:
            group = groups[line] = {}
        else:
            text, numbers = line.split("|")
            group[text] = [int(x) / 10 for x in numbers.split()]
    cues = [
        s.split("|")
        for s in (DATA / "senses.txt").read_text(encoding="utf-8").splitlines()
    ]
    assert all(len(c) == 6 for c in cues)
    assert all(len(v) == len(cues) for g in groups.values() for v in g.values())
    return groups, cues


def catalog():
    groups, cues = stimuli()
    words = [
        *INTERESTS,
        *FOODS,
        *(s for g in groups.values() for s in g),
        *(s for row in cues for s in row),
    ]
    return {"objects": {w: w for w in words}}


if __name__ == "__main__":
    write_index(INDEX, catalog(), local_encoder())
