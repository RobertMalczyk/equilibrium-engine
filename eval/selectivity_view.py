"""Create a standalone HTML inspector for both pre-registered experiments."""

import json
from pathlib import Path

from eval.selectivity import REPORT as FIRST
from eval.selectivity_replication import REPORT as SECOND
from eval.selectivity_replication import STRESS
from experiment.preference_data import ROOT
from experiment.selectivity_data import FRESH, MATCHED, REPLICATION, records


def bundle(groups, report):
    result = json.loads(report.read_text())
    stories = {f"{g}/{i}": row for g in groups for i, row in enumerate(records(g), 1)}
    comparisons = {}
    for s, runs in result["results"].items():
        comparisons[s] = {}
        for mode, body in runs.items():
            comparisons[s][mode] = {
                "metrics": body["metrics"],
                "rows": {
                    r["case"] + "/" + r["npc"]: {
                        "before": r["before"],
                        "after": r["branches"][0]["after"],
                        "choice": r["branches"][0]["choice"],
                    }
                    for r in body["rows"]
                },
            }
    return {
        "selected": result["selected"],
        "stories": stories,
        "comparisons": comparisons,
    }


def build(dest):
    contents = [
        bundle(FRESH, FIRST),
        bundle(REPLICATION, SECOND),
        bundle(MATCHED, STRESS),
    ]
    encoded = json.dumps(contents, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html.replace("/*DATA*/", encoded), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build(ROOT / "build/Selektywnosc.html")
