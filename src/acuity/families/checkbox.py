"""Form checkbox: which option is ticked? Knob = ink contrast of the tick mark (faint pencil on a scan)."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw

from ..common import SS, STYLES, Task, font, rng_for

NAME, KNOB = "checkbox", "contrast"
LEVELS = [0.015, 0.03, 0.05, 0.08, 0.13, 0.25, 0.5]
EASY_HIGH = True
FONT_PX = 13
FORMS = {
    "Preferred payment method": ["UPI", "Credit card", "Debit card", "Net banking", "Cash", "Cheque", "Wallet"],
    "Account type": ["Savings", "Current", "Salary", "NRE", "NRO", "Joint", "Fixed deposit"],
    "Delivery slot": ["Morning", "Afternoon", "Evening", "Night", "Weekend", "Any time", "Pickup"],
    "Department": ["Sales", "Finance", "Legal", "HR", "Operations", "Support", "Research"],
}


def make(seed: int, knob: float, style: int = 0, counterfactual: bool = False) -> Task:
    r = rng_for(seed)
    field = str(r.choice(list(FORMS)))
    n = int(r.integers(4, 8))
    opts = [str(o) for o in r.choice(FORMS[field], n, replace=False)]
    ticked = int(r.integers(0, n))
    if counterfactual:
        ticked = (ticked + int(r.integers(1, n))) % n
    spec = {"field": field, "options": opts, "ticked": ticked, "contrast": knob, "mark": str(r.choice(["tick", "cross"]))}
    master = render(spec, STYLES[style])
    return Task(NAME, seed, knob, KNOB, f"In this form, which option is marked for '{field}'?", opts[ticked], "choice",
                spec, choices=opts, ocr_tokens=opts, style=style, master=master,
                image=master.resize((master.width // SS, master.height // SS), Image.LANCZOS))


def render(spec: dict, st: dict) -> Image.Image:
    f = FONT_PX * SS
    reg = font(st["font"], f)
    lh, box = round(f * 2.0), round(f * 1.1)
    W, H = f * 24, lh * (len(spec["options"]) + 3)
    img = Image.new("RGB", (W, H), st["paper"])
    d = ImageDraw.Draw(img)
    x0, y = 2 * f, f
    d.text((x0, y), f"{spec['field']}:", font=reg, fill=st["ink"])
    y += lh * 1.5
    # Mark colour blends ink into paper: contrast 1.0 = full ink, 0.015 = barely visible.
    mark = tuple(round(p + (i - p) * spec["contrast"]) for p, i in zip(st["paper"], st["ink"]))
    for k, opt in enumerate(spec["options"]):
        d.rectangle((x0, y, x0 + box, y + box), outline=st["ink"], width=SS)
        d.text((x0 + box + f, y - f * 0.1), opt, font=reg, fill=st["ink"])
        if k == spec["ticked"]:
            m, w = box * 0.2, round(SS * 2.5)
            if spec["mark"] == "tick":
                d.line([(x0 + m, y + box * 0.55), (x0 + box * 0.42, y + box - m), (x0 + box - m, y + m)], fill=mark, width=w)
            else:
                d.line([(x0 + m, y + m), (x0 + box - m, y + box - m)], fill=mark, width=w)
                d.line([(x0 + m, y + box - m), (x0 + box - m, y + m)], fill=mark, width=w)
        y += lh
    return img


def solve2(spec: dict) -> str:
    return [o for k, o in enumerate(spec["options"]) if k == spec["ticked"]][0]


def pixel_check(task: Task) -> list[str]:
    """Find square boxes by contour, measure interior darkness; the darkest must be the answer, by a margin."""
    g = np.asarray(task.master.convert("L")).astype(float)
    bw = (g < g.max() - 60).astype(np.uint8)  # box outlines are full ink
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        square = abs(w - h) <= 2 * SS and FONT_PX * SS * 0.8 < w < FONT_PX * SS * 1.5
        if square and cv2.contourArea(c) > 0.9 * w * h:  # a box outline encloses its whole bbox; glyphs don't
            boxes.append((y, x, w, h))
    boxes.sort()
    if len(boxes) != len(task.spec["options"]):
        return [f"pixel: found {len(boxes)} boxes, expected {len(task.spec['options'])}"]
    dark = [g.max() - g[y + 3 * SS:y + h - 3 * SS, x + 3 * SS:x + w - 3 * SS].mean() for y, x, w, h in boxes]
    errs = []
    if int(np.argmax(dark)) != task.spec["ticked"]:
        errs.append("pixel: darkest box is not the answer")
    s = np.sort(dark)
    if s[-1] - s[-2] < 0.05:
        errs.append("resolvability: tick indistinguishable from empty box")
    return errs
