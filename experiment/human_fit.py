"""Train only from the public source archives and the frozen design panel."""

import json
from time import perf_counter

from engine.semantic import load_index
from experiment.human_data import CATALOGS, DATA, INDEX, catalog, ratings, stimuli
from experiment.population import population, sensory

MODEL = DATA / "model.json"
REPORT = DATA / "report.json"


def fit():
    index = load_index(INDEX)
    assert index.catalog["objects"] == catalog()["objects"]
    models, results = {}, {}
    for name, data in ratings().items():
        models[name], results[name] = population(data, CATALOGS[name], index)
    context, summary = sensory(*stimuli(), index)
    return (
        dict(encoder=[index.model, index.revision], population=models, sensory=context),
        dict(population=results, sensory=summary),
    )


if __name__ == "__main__":
    start = perf_counter()
    for path, result in zip((MODEL, REPORT), fit(), strict=True):
        path.write_text(
            json.dumps(result, indent=2 if path == REPORT else None, allow_nan=False)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
    print(f"Fitted in {perf_counter() - start:.2f} seconds")
