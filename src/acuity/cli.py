"""acuity: an eye exam for multimodal AI."""
from __future__ import annotations

import argparse
import json
import os
import urllib.request


def load_env(path: str = ".env"):
    """KEY=value lines from a gitignored .env; real environment variables win."""
    if os.path.exists(path):
        for line in open(path):
            k, sep, v = line.strip().partition("=")
            if sep and not k.startswith("#"):
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def main(argv=None):
    load_env()
    p = argparse.ArgumentParser(prog="acuity", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate + verify a task set")
    g.add_argument("--out", default="out")
    g.add_argument("--seed", type=int, default=2026)
    g.add_argument("--reps", type=int, default=6)
    g.add_argument("--twins", type=int, default=2)
    g.add_argument("--families", nargs="*")
    e = sub.add_parser("eval", help="run a model (provider:model_id) over a task set")
    e.add_argument("model")
    e.add_argument("--tasks", default="out")
    e.add_argument("--results", default="results")
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--blind", action="store_true", help="image-free control")
    e.add_argument("--repeat", type=int, default=0, help="repeat-run index (variance study)")
    e.add_argument("--limit", type=int)
    e.add_argument("--variant", help="only this variant (prefix), e.g. clean (the 168-task core) or twin")
    e.add_argument("--family", help="only this task family")
    an = sub.add_parser("analyze", help="summarise results into results/summary.json")
    an.add_argument("--tasks", default="out")
    an.add_argument("--results", default="results")
    h = sub.add_parser("human", help="build the blind human-baseline page (out/human.html)")
    h.add_argument("--tasks", default="out")
    h.add_argument("--per-level", type=int, default=3)
    hi = sub.add_parser("human-import", help="import human_results.json as a run named human:<name>")
    hi.add_argument("file")
    hi.add_argument("--name", required=True)
    hi.add_argument("--tasks", default="out")
    hi.add_argument("--results", default="results")
    rp = sub.add_parser("report", help="build report/index.html")
    rp.add_argument("--tasks", default="out")
    rp.add_argument("--results", default="results")
    rp.add_argument("--out", default="report")
    m = sub.add_parser("models", help="list OpenRouter models that accept images")
    m.add_argument("--grep", default="")
    a = p.parse_args(argv)

    if a.cmd == "generate":
        from .pipeline import generate
        print(json.dumps(generate(a.out, a.seed, a.reps, a.twins, a.families), indent=2))
    elif a.cmd == "eval":
        from .evaluate import run
        print(run(a.tasks, a.model, a.results, a.workers, a.blind, a.repeat, limit=a.limit, variant=a.variant,
                  family=a.family))
    elif a.cmd == "analyze":
        from .analyze import save
        s = save(a.tasks, a.results, f"{a.results}/summary.json")
        for model, m in s.items():
            for fam, f in m["families"].items():
                fit = f["fit"]
                th = f"{fit['threshold']:.3g} [{fit['ci'][0]:.3g}, {fit['ci'][1]:.3g}] ({fit['status']})" if "threshold" in fit else fit["status"]
                print(f"{model:28s} {fam:9s} acc {f['accuracy']:.2f}  breaking point {f['knob']}={th}")
    elif a.cmd == "human":
        from .human import build
        print(build(a.tasks, a.per_level))
    elif a.cmd == "human-import":
        from .human import import_answers
        print(import_answers(a.file, a.name, a.tasks, a.results))
    elif a.cmd == "report":
        from .report import build as build_report
        print(build_report(a.tasks, a.results, a.out))
    elif a.cmd == "models":
        data = json.load(urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30))["data"]
        for d in data:
            if "image" in d.get("architecture", {}).get("input_modalities", []) and a.grep.lower() in d["id"].lower():
                pr = d.get("pricing", {})
                print(f"{d['id']:60s} in ${float(pr.get('prompt', 0)) * 1e6:7.3f}/M  "
                      f"img ${float(pr.get('image', 0) or 0):.5f}")


if __name__ == "__main__":
    main()
