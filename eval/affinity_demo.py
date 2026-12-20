"""Local inn demo. Run python -m eval.affinity_demo --open or --report."""

from __future__ import annotations

import argparse
import json
import math
import webbrowser
from dataclasses import replace
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

from engine import affinity_field
from engine.runtime import init_runtime
from engine.schema import RawEvent
from engine.simulation import tick
from engine.yaml_io import load_persona

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ("stew", "soup", "bread")


@lru_cache(maxsize=1)
def configs():
    params = yaml.safe_load(
        (ROOT / "data/affinity/inn.yaml").read_text(encoding="utf-8")
    )
    cfg = load_persona(
        ROOT / "data/personas/lutek.yaml", ROOT / "calibration/defaults.yaml", params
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


@lru_cache(maxsize=1)
def sample_grid():
    """Precompute diagnostic locations. These are never inserted into the game vocabulary."""
    field = configs()[0].affinity_field
    size = 24
    points = {}
    for i in range(size + 1):
        for j in range(size + 1 - i):
            v = (i, j, size - i - j)
            norm = math.hypot(*v)
            points[f"{i},{j}"] = tuple(x / norm for x in v)
    sample = replace(field, coordinates=points, baseline=None)
    initial = {k: affinity_field.resolve(k, sample) for k in points}
    return size, sample, initial


def field_map(runtime):
    """Evaluate the same engine kernel on mixtures of mushrooms, broth and grain."""
    size, sample, initial = sample_grid()

    def fractions(coord):
        return [v / sum(coord) for v in coord[:2]]

    return {
        "size": size,
        "points": [
            [
                *fractions(coord),
                initial[k],
                affinity_field.resolve(k, sample, values=runtime.affinity_values),
            ]
            for k, coord in sample.coordinates.items()
        ],
        "items": {
            k: fractions(runtime.config.affinity_field.coordinates[k]) for k in ITEMS
        },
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
            params,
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


def play(steps):
    """Replay from fresh NPCs for undo, deterministic sharing and independent browser tabs."""
    if not isinstance(steps, list) or len(steps) > 100:
        raise ValueError("expected at most 100 steps")
    cfg, static, wait_ticks = configs()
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
    return {"frames": frames, "field": field_map(live)}


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.respond(Path(__file__).with_suffix(".html").read_bytes(), "text/html")

    def do_POST(self):
        if self.path != "/play":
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
            result = play(request.get("steps"))
        except (ValueError, RecursionError):
            self.send_error(400)
            return
        self.respond(json.dumps(result).encode(), "application/json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
    if args.people:
        print(json.dumps(social_report(), indent=2))
        return
    if args.report:
        steps = [("stew", -1), ("stew", -1), ("soup", 0), ("idle", 0), ("stew", 1)]
        actions = [{"item": i, "outcome": v} for i, v in steps]
        print(
            json.dumps({"steps": actions, "frames": play(actions)["frames"]}, indent=2)
        )
        return
    configs()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Equilibrium Engine   {url}   (Ctrl+C to stop)", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
