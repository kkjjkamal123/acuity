"""Turn raw results into the numbers the report shows. Pure functions over tasks.jsonl + results/*.jsonl."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from .evaluate import load
from .families import FAMILIES
from .grade import grade, to_number
from .verify import norm
from .psycho import fit_ci


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(c - h), float(c + h)]


def chance(t: dict) -> float:
    return 1 / len(t["choices"]) if t["kind"] == "choice" else 0.0


def latest(path, tasks: dict) -> dict:
    """Last record per task id, only if it was answered on the current image (sha256 match)."""
    return {r["id"]: r for r in load(path) if r["id"] in tasks and r.get("sha256") == tasks[r["id"]]["sha256"]}


def analyze(tasks_dir: str = "out", results_dir: str = "results") -> dict:
    tasks = {t["id"]: t for t in load(Path(tasks_dir) / "tasks.jsonl")}
    runs = defaultdict(dict)  # model -> tag -> {id: rec}
    for p in sorted(Path(results_dir).glob("*.jsonl")):
        recs = latest(p, tasks)
        for r in recs.values():  # re-grade from raw replies so grader fixes apply retroactively, at no API cost
            if r.get("tools"):  # answered with tool help (e.g. code reading pixels): not a vision result
                r["error"] = "tool_used"
            if r["id"] in tasks and "error" not in r:
                r["parsed"], r["correct"] = grade(tasks[r["id"]], r["raw"])
        if recs:
            first = next(iter(recs.values()))
            runs[first["model"]][first["tag"]] = recs
    out = {}
    for model, tags in runs.items():
        main = {i: r for i, r in tags.get("main", {}).items() if i in tasks and "error" not in r}
        m = {"n": len(main), "errors": sum("error" in r for r in tags.get("main", {}).values()), "families": {}}
        for name, fam in FAMILIES.items():
            clean = [(tasks[i], r) for i, r in main.items() if tasks[i]["family"] == name and tasks[i]["variant"] == "clean"]
            if not clean:
                continue
            f = {"knob": fam.KNOB, "levels": []}
            for lv in fam.LEVELS:
                ys = [r["correct"] for t, r in clean if t["knob"] == lv]
                f["levels"].append({"x": lv, "n": len(ys), "acc": float(np.mean(ys)) if ys else None,
                                    "ci": wilson(sum(ys), len(ys))})
            x = [t["knob"] for t, _ in clean]
            y = [r["correct"] for _, r in clean]
            g = float(np.mean([chance(t) for t, _ in clean]))
            f["accuracy"] = float(np.mean(y))
            f["accuracy_ci"] = wilson(sum(y), len(y))
            f["chance"] = g
            f["fit"] = fit_ci(x, y, g, fam.EASY_HIGH) if 0 < sum(y) < len(y) else \
                {"status": "all_correct" if sum(y) else "all_wrong"}
            f["invariance"] = invariance(tasks, main, name)
            f["counterfactual"] = counterfactual(tasks, main, name)
            f["degradation"] = degradation(tasks, main, name)
            m["families"][name] = f
        if "blind" in tags:
            b = [(tasks[i], r) for i, r in tags["blind"].items() if i in tasks and "error" not in r]
            m["blind"] = {"n": len(b), "acc": float(np.mean([r["correct"] for _, r in b])) if b else None,
                          "chance": float(np.mean([chance(t) for t, _ in b])) if b else None}
        reps = [tags[k] for k in sorted(tags) if k.startswith("rep")]
        if reps:
            m["repeat_agreement"] = repeat_agreement([main, *reps])
        out[model] = m
    return out


def canon(t: dict, v) -> str:
    """Normalised answer, so '5,512.7' and '5512.7' count as the same reply."""
    if t["kind"] == "number":
        x = to_number(v) if v is not None else None
        return "none" if x is None else f"{x:.2f}"
    return norm(v) if v is not None else "none"


def invariance(tasks, main, fam) -> dict | None:
    """Share of groups where the model gives the same answer on the clean item and every restyled/degraded twin."""
    groups = defaultdict(list)
    for i, r in main.items():
        t = tasks[i]
        if t["family"] == fam and t["variant"] != "counterfactual":
            groups[t["group"]].append(canon(t, r["parsed"]))
    full = [len(set(v)) == 1 for v in groups.values() if len(v) >= 2]
    return {"groups": len(full), "same_answer": float(np.mean(full))} if full else None


def degradation(tasks, main, fam) -> dict | None:
    """Paired: each scan-degraded twin that plain OCR can still read vs its own clean original."""
    pairs = []
    for i, r in main.items():
        t = tasks[i]
        if t["family"] == fam and t["variant"].startswith("twin") and t["spec"].get("degraded_ocr_ok"):
            c = main.get(f"{t['group']}_clean")
            if c:
                pairs.append((c["correct"], r["correct"]))
    if not pairs:
        return None
    return {"clean_acc": float(np.mean([a for a, _ in pairs])), "legible_twin_acc": float(np.mean([b for _, b in pairs])),
            "n_pairs": len(pairs)}


def counterfactual(tasks, main, fam) -> dict | None:
    """When the data changes, does the answer change? Correct on both clean and counterfactual = truly reading."""
    pairs = []
    for i, r in main.items():
        t = tasks[i]
        if t["family"] == fam and t["variant"] == "counterfactual":
            c = main.get(f"{t['group']}_clean")
            if c:
                pairs.append((c["correct"], r["correct"]))
    if not pairs:
        return None
    return {"pairs": len(pairs), "both_correct": float(np.mean([a and b for a, b in pairs])),
            "clean_only": float(np.mean([a and not b for a, b in pairs]))}


def repeat_agreement(runs: list[dict]) -> dict:
    ids = set.intersection(*(set(r) for r in runs))
    same = [len({str(r[i]["parsed"]) for r in runs}) == 1 for i in ids]
    return {"items": len(ids), "runs": len(runs), "identical": float(np.mean(same)) if same else None}


def save(tasks_dir="out", results_dir="results", path="results/summary.json") -> dict:
    s = analyze(tasks_dir, results_dir)
    Path(path).write_text(json.dumps(s, indent=1))
    return s
