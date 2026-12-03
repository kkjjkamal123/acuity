"""Financial table lookup. Knob = number of rows (density); font size fixed."""
from __future__ import annotations

from PIL import Image, ImageDraw

from ..common import STYLES, Task, font, rng_for

NAME, KNOB = "table", "rows"
LEVELS = [8, 16, 32, 48, 64, 96, 128]
EASY_HIGH = False
FONT_PX = 12
TS = 2  # master scale: 24px glyphs are enough for OCR and keep 128-row masters small
A = ["Apex", "Birch", "Cedar", "Delta", "Ember", "Falcon", "Granite", "Harbor", "Indigo", "Juniper", "Krypton",
     "Lotus", "Monarch", "Nimbus", "Orion", "Pioneer"]
B = ["Ltd", "Corp", "Infra", "Labs", "Foods", "Steel", "Power", "Pharma"]
METRICS = ["Revenue", "Cost", "EBITDA", "Net Profit", "Capex", "Debt", "Cash"]


def make(seed: int, knob: float, style: int = 0, counterfactual: bool = False) -> Task:
    r = rng_for(seed)
    n = int(knob)
    names = [f"{A[i // len(B)]} {B[i % len(B)]}" for i in r.choice(len(A) * len(B), n, replace=False)]
    cols = [str(c) for c in r.choice(METRICS, 5, replace=False)]
    vals = [[round(float(v), 1) for v in r.uniform(10, 9999, len(cols))] for _ in names]
    ti, tj = int(r.integers(0, n)), int(r.integers(0, len(cols)))
    if counterfactual:
        vals[ti][tj] = round(vals[ti][tj] + float(r.uniform(50, 900)) * (1 if vals[ti][tj] < 5000 else -1), 1)
    spec = {"rows": names, "cols": cols, "vals": vals, "ti": ti, "tj": tj}
    ans = vals[ti][tj]
    master = render(spec, STYLES[style])
    return Task(NAME, seed, knob, KNOB, f"In this table, what is the {cols[tj]} of {names[ti]} (in INR crore)?", ans,
                "number", spec, tol=0.05, ocr_tokens=[f"{ans:,.1f}", names[ti].split()[0]], style=style,
                master=master, image=master.resize((master.width // TS, master.height // TS), Image.LANCZOS))


def render(spec: dict, st: dict) -> Image.Image:
    f = FONT_PX * TS
    reg = font(st["font"], f)
    lh, cw = round(f * 1.7), round(f * 0.62)
    xs = [0, 16] + [16 + 11 * k for k in range(1, len(spec["cols"]))]
    W = cw * (xs[-1] + 11) + 4 * f
    H = lh * (len(spec["rows"]) + 3) + 2 * f
    img = Image.new("RGB", (W, H), st["paper"])
    d = ImageDraw.Draw(img)
    x0, y0 = 2 * f, f
    d.text((x0, y0), "FY2026 summary (INR crore)", font=reg, fill=st["ink"])
    y = y0 + lh * 1.5
    zebra = tuple(max(0, c - 14) for c in st["paper"])
    for i, row in enumerate([["Company", *spec["cols"]], *[[nm, *(f"{v:,.1f}" for v in vs)]
                                                            for nm, vs in zip(spec["rows"], spec["vals"])]]):
        if st["grid"] == "y" and i % 2 == 0 and i:
            d.rectangle((x0 - f // 2, y, W - x0 + f // 2, y + lh), fill=zebra)
        for k, v in enumerate(row):
            d.text((x0 + cw * xs[k], y + f * 0.3), v, font=reg, fill=st["ink"])
        if st["grid"] == "both" or i == 0:
            d.line((x0 - f // 2, y + lh, W - x0 + f // 2, y + lh), fill=st["ink"], width=TS)
        y += lh
    return img


def solve2(spec: dict) -> float:
    """Independent solver: lookup via header/row-name dicts, not indices."""
    table = {nm: dict(zip(spec["cols"], vs)) for nm, vs in zip(spec["rows"], spec["vals"])}
    return table[spec["rows"][spec["ti"]]][spec["cols"][spec["tj"]]]
