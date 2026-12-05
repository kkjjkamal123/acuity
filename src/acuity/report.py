"""Static, offline HTML report: report/index.html + the gallery images it references."""
from __future__ import annotations

import json
import shutil
from collections import defaultdict
from datetime import date
from pathlib import Path

from .analyze import analyze, latest
from .evaluate import load
from .families import FAMILIES
from .grade import grade

KNOB_LABEL = {
    "bar": ("Gap between the two tallest bars", "%", "larger gap = easier"),
    "invoice": ("Font size", "px", "larger text = easier"),
    "table": ("Rows in the table", "", "fewer rows = easier"),
    "checkbox": ("Tick-mark contrast", "", "darker mark = easier"),
}
FAMILY_TITLE = {"bar": "Bar chart: which bar is tallest?", "invoice": "Invoice: read a field",
                "table": "Financial table: look up a cell", "checkbox": "Form: which box is ticked?"}


def gallery(tasks: dict, results_dir: str, per_family: int = 3) -> list[dict]:
    """Failures at the easiest levels first: the most telling mistakes."""
    wrong = defaultdict(list)
    for p in sorted(Path(results_dir).glob("*.jsonl")):
        for i, r in latest(p, tasks).items():
            if "error" in r or r.get("tools") or r["tag"] != "main" or r["model"].startswith("human"):  # with-image answers only
                continue
            parsed, ok = grade(tasks[i], r["raw"])
            if not ok:
                wrong[i].append({"model": r["model"], "said": "" if parsed is None else str(parsed)})
    for ms in wrong.values():  # lead with the strongest (frontier) model that got it wrong
        ms.sort(key=lambda w: w["model"].startswith("ollama"))
    by_fam = defaultdict(list)
    for i, ms in wrong.items():
        t = tasks[i]
        lv = FAMILIES[t["family"]].LEVELS
        ease = lv.index(t["knob"]) if FAMILIES[t["family"]].EASY_HIGH else len(lv) - 1 - lv.index(t["knob"])
        by_fam[t["family"]].append((-ease, -len(ms), i, ms))
    out = []
    for fam, items in by_fam.items():
        picked, seen = [], set()
        for item in sorted(items):  # easiest first, but show a variety of models rather than one weak model's misses
            lead = item[3][0]["model"]
            if lead not in seen:
                picked.append(item)
                seen.add(lead)
            if len(picked) == per_family:
                break
        for _, _, i, ms in picked:
            t = tasks[i]
            out.append({"id": i, "family": fam, "question": t["question"], "truth": str(t["answer"]),
                        "knob": t["knob"], "variant": t["variant"], "wrong": ms})
    return out


def build(tasks_dir: str = "out", results_dir: str = "results", out_dir: str = "report") -> Path:
    tasks = {t["id"]: t for t in load(Path(tasks_dir) / "tasks.jsonl")}
    summary = analyze(tasks_dir, results_dir)
    gen = json.loads((Path(tasks_dir) / "summary.json").read_text())
    rejects = load(Path(tasks_dir) / "rejections.jsonl")
    gal = gallery(tasks, results_dir)
    outp = Path(out_dir)
    (outp / "img").mkdir(parents=True, exist_ok=True)
    for g in gal:  # task images aren't in git (152 MB); the committed report/img copies serve a fresh checkout
        src, dst = Path(tasks_dir) / "img" / f"{g['id']}.png", outp / "img" / f"{g['id']}.png"
        if src.exists():
            shutil.copy(src, dst)
        elif not dst.exists():
            raise FileNotFoundError(f"{src} missing: run `acuity generate --out {tasks_dir}` first")
    data = {
        "date": date.today().isoformat(), "gen": gen, "rejections": len(rejects),
        "reject_reasons": sorted({e.split(":")[0] for r in rejects for e in r["errors"]}),
        "families": {n: {"levels": f.LEVELS, "easy_high": f.EASY_HIGH, "label": KNOB_LABEL[n],
                         "title": FAMILY_TITLE[n]} for n, f in FAMILIES.items()},
        "models": summary, "gallery": gal,
    }
    page = (Path(__file__).parent / "report_template.html").read_text()
    (outp / "index.html").write_text(page.replace("__DATA__", json.dumps(data).replace("</", "<\\/")))
    return outp / "index.html"
