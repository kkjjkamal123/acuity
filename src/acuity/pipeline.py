"""Generate a verified task set: every family x level x rep, each with nuisance twins and a counterfactual."""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import nuisance
from .common import STYLES, rng_for, sha256
from .families import FAMILIES
from .verify import legible_after_degradation, verify

MAX_ATTEMPTS = 6


def build_group(args) -> tuple[list, list]:
    """One base item and its variants. Returns (task records with images, rejection records)."""
    gseed, fi, name, li, rep, twins, out = args
    fam = FAMILIES[name]
    knob = fam.LEVELS[li]
    group = f"{name}_L{li}_r{rep:02d}"
    tasks, rejects = [], []
    for attempt in range(MAX_ATTEMPTS):
        seed = int(rng_for(gseed, fi, li, rep, attempt).integers(2**31))
        r = rng_for(seed, 7)
        base_style = int(r.integers(len(STYLES)))
        variants = [("clean", base_style, False, {})]
        for k in range(twins):  # twins: different style AND degradation, same data/answer
            variants.append((f"twin{k + 1}", int((base_style + 1 + k) % len(STYLES)), False, nuisance.sample(r)))
        variants.append(("counterfactual", base_style, True, {}))
        built = []
        for variant, style, cf, nz in variants:
            t = fam.make(seed, knob, style, counterfactual=cf)
            errs = verify(t, fam)
            if errs:
                rejects.append({"group": group, "variant": variant, "seed": seed, "errors": errs})
                if variant == "clean":
                    break  # base item failed: resample the whole group with a new seed
                continue
            t.id, t.group, t.variant, t.nuisance = f"{group}_{variant}", group, variant, nz
            t.image = nuisance.apply(t.image, nz, seed, STYLES[style]["paper"])
            t.sha256 = sha256(t.image)
            if nz:
                t.spec["degraded_ocr_ok"] = legible_after_degradation(t)
            t.image.save(Path(out) / "img" / f"{t.id}.png")
            built.append(t.record())
        if built and built[0]["variant"] == "clean":
            if cf_answer_changed(built):
                return built, rejects
            rejects.append({"group": group, "variant": "counterfactual", "seed": seed, "errors": ["cf: answer unchanged"]})
            return [b for b in built if b["variant"] != "counterfactual"], rejects
    return tasks, rejects


def cf_answer_changed(built: list) -> bool:
    cf = [b for b in built if b["variant"] == "counterfactual"]
    return not cf or cf[0]["answer"] != built[0]["answer"]


def generate(out: str, gseed: int = 2026, reps: int = 6, twins: int = 2, families=None, workers: int = 8) -> dict:
    outp = Path(out)
    (outp / "img").mkdir(parents=True, exist_ok=True)
    names = families or list(FAMILIES)
    jobs = [(gseed, list(FAMILIES).index(n), n, li, rep, twins, out)
            for n in names for li in range(len(FAMILIES[n].LEVELS)) for rep in range(reps)]
    tasks, rejects = [], []
    with ProcessPoolExecutor(workers) as ex:
        for t, r in ex.map(build_group, jobs, chunksize=4):
            tasks += t
            rejects += r
    tasks.sort(key=lambda t: t["id"])
    (outp / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks))
    (outp / "rejections.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rejects))
    summary = {"seed": gseed, "groups": len(jobs), "tasks": len(tasks), "rejected_renders": len(rejects),
               "by_family": {n: sum(t["family"] == n for t in tasks) for n in names}}
    (outp / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary
