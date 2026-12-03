"""Independent answer checks. A task ships only if every check passes."""
from __future__ import annotations

import re

import pytesseract
from PIL import Image

from .common import Task


def norm(s: str) -> str:
    return re.sub(r"[^0-9a-z.]", "", str(s).lower())


def same(a, b, tol: float = 1e-9) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= max(tol, 1e-9)
    return norm(a) == norm(b)


def ocr_check(task: Task) -> list[str]:
    """The tokens the answer depends on must be legible in the clean render (Tesseract read-back)."""
    img = task.master.convert("L")
    if img.width < 1000:  # chart renders are 1x; Tesseract wants ~30px glyphs
        img = img.resize((img.width * 3, img.height * 3), Image.LANCZOS)
    passes = [(img, 11), (img, 6), (img.resize((img.width // 2, img.height // 2), Image.LANCZOS), 6)]
    missing = {norm(t): t for t in task.ocr_tokens}
    for im, psm in passes:  # each token must be read back exactly by at least one OCR pass
        text = norm(pytesseract.image_to_string(im, config=f"--psm {psm}"))
        missing = {k: v for k, v in missing.items() if k not in text}
        if not missing:
            return []
    return [f"ocr: token {t!r} not legible" for t in missing.values()]


def legible_after_degradation(task: Task) -> bool:
    """Do the answer's tokens survive the nuisance degradation? Recorded, not gated: twins may legitimately be hard."""
    probe = Task(task.family, task.seed, task.knob, task.knob_name, task.question, task.answer, task.kind,
                 task.spec, ocr_tokens=task.ocr_tokens, master=task.image)
    return not ocr_check(probe)


def verify(task: Task, fam) -> list[str]:
    errs = [] if same(fam.solve2(task.spec), task.answer, task.tol) else ["solver2: disagrees with spec answer"]
    if hasattr(fam, "pixel_check"):
        errs += fam.pixel_check(task)
    return errs + ocr_check(task)
