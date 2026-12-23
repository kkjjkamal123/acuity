"""Run a model over a task set. Results are appended per task, so an interrupted run resumes and reruns are free."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .grade import grade
from .models import ask

FORMAT = {"choice": "one of the options, exactly as written", "number": "the number exactly as printed, without "
          "currency symbols or units", "text": "the text exactly as printed"}


def prompt(t: dict, blind: bool = False) -> str:
    s = t["question"]
    if t["kind"] == "choice":
        s += "\nOptions: " + "; ".join(t["choices"])
    if blind:
        s += "\n(No image is available. Give your best guess anyway.)"
    return s + f'\nAnswer with {FORMAT[t["kind"]]}. Reply with only JSON: {{"answer": ...}}'


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model)


def load(path) -> list[dict]:
    p = Path(path)
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def run(tasks_dir: str, model: str, results_dir: str, workers: int = 4, blind: bool = False, repeat: int = 0,
        only: set | None = None, limit: int | None = None, variant: str | None = None,
        family: str | None = None) -> Path:
    tasks = load(Path(tasks_dir) / "tasks.jsonl")
    if blind:  # image-free control: clean items only
        tasks = [t for t in tasks if t["variant"] == "clean"]
    if variant:  # prefix match: "twin" selects twin1 and twin2
        tasks = [t for t in tasks if t["variant"].startswith(variant)]
    if family:
        tasks = [t for t in tasks if t["family"] == family]
    if only:
        tasks = [t for t in tasks if t["id"] in only]
    tasks = tasks[:limit] if limit else tasks
    tag = "blind" if blind else f"rep{repeat}" if repeat else "main"
    out = Path(results_dir) / f"{slug(model)}__{tag}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["id"], r.get("sha256")) for r in load(out) if "error" not in r and not r.get("tools")}
    todo = [t for t in tasks if (t["id"], t["sha256"]) not in done]
    img = Path(tasks_dir) / "img"
    if todo and not blind and not img.is_dir():  # task images aren't in git (152 MB)
        raise SystemExit(f"{img} is missing: run `acuity generate --out rebuild`, then use `--tasks rebuild`")

    def one(t):
        png = None if blind else (img / f"{t['id']}.png").read_bytes()
        r = ask(model, prompt(t, blind), png)
        parsed, ok = grade(t, r["raw"]) if "error" not in r else (None, False)
        return {"id": t["id"], "sha256": t["sha256"], "model": model, "tag": tag, **r, "parsed": parsed, "correct": ok}

    with ThreadPoolExecutor(workers) as ex, out.open("a") as f:
        for i, rec in enumerate(ex.map(one, todo), 1):
            f.write(json.dumps(rec, default=str) + "\n")
            f.flush()
            if i % 25 == 0 or i == len(todo):
                print(f"  {model} [{tag}] {i}/{len(todo)}", flush=True)
    return out
