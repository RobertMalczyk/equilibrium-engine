"""Local inn demo. Run python -m eval.affinity_demo --open or --report."""

from __future__ import annotations

import argparse
import json
import webbrowser
from dataclasses import replace
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.semantic import load_index
from engine.simulation import tick
from engine.yaml_io import load_persona
from eval import cup_demo

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ("stew", "soup", "bread")


@lru_cache(maxsize=1)
def world():
    return load_index(ROOT / "data/affinity/world.minilm.json")


@lru_cache(maxsize=2)
def configs(calibrated=False):
    params = yaml.safe_load(
        (ROOT / "data/affinity/inn.yaml").read_text(encoding="utf-8")
    )
    if calibrated:
        fit = ROOT / "experiment/trajectory_fit.json"
        model = json.loads(fit.read_text(encoding="utf-8"))["model"]
        field = params["affinity_field"]
        field.update(model["kernel"])
        field["learning"].update(model["learning"]["field"])
    cfg = load_persona(
        ROOT / "data/personas/lutek.yaml",
        ROOT / "calibration/defaults.yaml",
        world().overlay(params),
    )
    static = replace(cfg, affinity_field=replace(cfg.affinity_field, learning=None))
    wait_ticks = round(params["affinity_field"]["learning"]["half_life"] / cfg.dt)
    return cfg, static, wait_ticks


def meal(t, item, outcome=0):
    return RawEvent(
        type="food_given",
        t=t,
        source="marta",
        item=item,
        context={"affinity_experience": outcome},
    )


def probe(runtime):
    """Cold-start comparison. Transfer only the anchor memory, keeping mood and history equal."""
    test = init_runtime(runtime.config, {"affinity_values": runtime.affinity_values})
    return tick(test, 0, meal(0, "soup")).selection.action


@lru_cache(maxsize=2)
def catalog_rows(calibrated=False):
    """Retrieve neighbors in the full embedding space. The labels are UI copy only."""
    index = world()
    labels = yaml.safe_load(
        (ROOT / "data/affinity/labels_pl.yaml").read_text(encoding="utf-8")
    )
    static = init_runtime(configs(calibrated)[1])
    return [
        {
            "id": key,
            "label": labels.get(key, text),
            "start": static.affinity(key),
            "similarity": {item: index.similarity(key, item) for item in ITEMS},
        }
        for key, text in index.catalog["objects"].items()
    ]


def field_map(runtime, calibrated=False):
    return {
        "model": world().model.split("/")[-1],
        "dimensions": world().dimensions,
        "points": [
            {**row, "current": runtime.affinity(row["id"])}
            for row in catalog_rows(calibrated)
        ],
    }


def social_report():
    """Same insult and help, with and without transfer to the second stranger."""
    params = yaml.safe_load(
        (ROOT / "data/affinity/people.yaml").read_text(encoding="utf-8")
    )
    report = {}
    for mode in ("learning", "static"):
        if mode == "static":
            del params["people_field"]["learning"]
        cfg = load_persona(
            ROOT / "data/personas/lutek.yaml",
            ROOT / "calibration/defaults.yaml",
            world().overlay(params),
        )
        rt = init_runtime(cfg)
        before = rt.first_impression("aleks")
        tick(rt, 0, RawEvent(t=0, type="insult", source="bruno"))
        after = rt.first_impression("aleks")
        distant = rt.first_impression("iga")
        trace = tick(rt, 1, RawEvent(t=1, type="help", source="aleks"))
        report[mode] = {
            "aleks_before": before,
            "aleks_after_bruno_insult": after,
            "iga_after_bruno_insult": distant,
            "aleks_after_personal_help": rt.relations["aleks"],
            "response_to_help": trace.selection.action,
        }
    return report


def play(steps, *, calibrated=False):
    """Replay from fresh NPCs for undo, deterministic sharing and independent browser tabs."""
    if not isinstance(steps, list) or len(steps) > 100:
        raise ValueError("expected at most 100 steps")
    cfg, static, wait_ticks = configs(calibrated)
    live, control = init_runtime(cfg), init_runtime(static)
    baseline = probe(control)

    def frame(action=None, used=None, comparison=None):
        return {
            "values": {key: live.affinity(key) for key in ITEMS},
            "action": action,
            "used": used,
            "control": comparison,
            "probe": probe(live),
            "baseline": baseline,
        }

    frames = [frame()]
    t = 0
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("expected an object for each step")
        item, outcome = step.get("item"), step.get("outcome")
        if type(outcome) is not int or outcome not in (-1, 0, 1):
            raise ValueError("invalid outcome")
        if item == "idle" and outcome == 0:
            for _ in range(wait_ticks):
                tick(live, t)
                tick(control, t)
                t += 1
            frames.append(frame())
        elif item in ITEMS:
            event = meal(t, item, outcome)
            trace = tick(live, t, event)
            other = tick(control, t, event)
            t += 1
            frames.append(
                frame(
                    trace.selection.action,
                    trace.eff_inputs["preference_match"][0].value,
                    other.selection.action,
                )
            )
        else:
            raise ValueError("invalid dish")
    return {
        "variant": "calibrated" if calibrated else "default",
        "wait_seconds": wait_ticks * cfg.dt,
        "frames": frames,
        "field": field_map(live, calibrated),
    }


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/cup":
            self.respond(
                Path(__file__).with_name("cup_demo.html").read_bytes(), "text/html"
            )
            return
        if self.path != "/":
            self.send_error(404)
            return
        self.respond(Path(__file__).with_suffix(".html").read_bytes(), "text/html")

    def do_POST(self):
        if self.path not in ("/play", "/cup/play"):
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if (
                not 0 < size <= 16384
                or self.headers.get_content_type() != "application/json"
            ):
                raise ValueError("expected JSON")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("expected steps")
            if self.path == "/cup/play":
                result = cup_demo.play(request.get("steps"), request.get("item"))
            else:
                result = play(
                    request.get("steps"),
                    calibrated=getattr(self.server, "calibrated", False),
                )
        except (ValueError, RecursionError):
            self.send_error(400)
            return
        self.respond(json.dumps(result).encode(), "application/json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cup",
        action="store_true",
        help="start with an ambiguous drink offer using the fitted object field",
    )
    parser.add_argument(
        "--calibrated",
        action="store_true",
        help="use fitted object-field parameters from experiment/trajectory_fit.json",
    )
    parser.add_argument(
        "--people",
        action="store_true",
        help="compare two first encounters without starting a server",
    )
    parser.add_argument(
        "--report", action="store_true", help="print a replay without starting a server"
    )
    parser.add_argument(
        "--open", action="store_true", help="open in the default browser"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="local port (default: automatically selected)",
    )
    args = parser.parse_args()
    if args.cup and args.people:
        parser.error("--cup and --people are separate experiments")
    if args.people:
        if args.calibrated:
            parser.error("--calibrated applies only to the object field")
        print(json.dumps(social_report(), indent=2))
        return
    if args.report:
        if args.cup:
            print(json.dumps(cup_demo.report(), indent=2))
            return
        steps = [("stew", -1), ("stew", -1), ("soup", 0), ("idle", 0), ("stew", 1)]
        actions = [{"item": i, "outcome": v} for i, v in steps]
        replay = play(actions, calibrated=args.calibrated)
        del replay["field"]
        print(json.dumps({"steps": actions, **replay}, indent=2))
        return
    if args.cup:
        cup_demo.setup()
    else:
        configs(args.calibrated)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.calibrated = args.calibrated
        url = f"http://127.0.0.1:{server.server_port}/" + ("cup" if args.cup else "")
        print(f"Equilibrium Engine   {url}   (Ctrl+C to stop)", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
