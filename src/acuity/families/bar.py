"""Bar chart: which bar is tallest? Knob = relative gap between the two tallest bars (%)."""
from __future__ import annotations

import cv2
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PIL import Image

from ..common import MPL_FONTS, STYLES, Task, rng_for

NAME, KNOB = "bar", "gap_pct"
LEVELS = [0.5, 0.75, 1, 1.5, 2, 3, 5]
EASY_HIGH = True  # larger knob = easier
LABELS = ["Apex", "Birch", "Cedar", "Dune", "Ember", "Flint", "Grove", "Haven", "Iris", "Jade", "Kite", "Lumen",
          "Maple", "Nova", "Onyx", "Pine"]
TITLES = ["Units sold by product", "Quarterly revenue by region", "Support tickets by team", "Orders by store"]


def make(seed: int, knob: float, style: int = 0, counterfactual: bool = False) -> Task:
    r = rng_for(seed)
    n = int(r.integers(4, 9))
    labels = [str(x) for x in r.choice(LABELS, n, replace=False)]
    top = float(r.uniform(60, 95))
    second = top * (1 - knob / 100)
    rest = r.uniform(0.25 * top, 0.9 * second, n - 2)
    vals = np.array([top, second, *rest])
    order = r.permutation(n)
    values = np.empty(n)
    values[order] = vals  # position order[0] holds the tallest, order[1] the runner-up
    if counterfactual:  # swap the two tallest: same gap, different answer
        values[order[0]], values[order[1]] = values[order[1]], values[order[0]]
    values = [round(float(v), 2) for v in values]
    title = str(r.choice(TITLES))
    spec = {"labels": labels, "values": values, "title": title}
    answer = labels[int(np.argmax(values))]
    img = render(spec, STYLES[style])
    return Task(NAME, seed, knob, KNOB, "Which category has the tallest bar in this chart?", answer, "choice", spec,
                choices=labels, ocr_tokens=labels, style=style, master=img, image=img)


def render(spec: dict, st: dict) -> Image.Image:
    fig = Figure(figsize=(6.4, 6.4), dpi=100)
    FigureCanvasAgg(fig)
    fig.patch.set_facecolor(np_rgb(st["paper"]))
    ax = fig.add_subplot()
    ax.set_facecolor(np_rgb(st["paper"]))
    x = np.arange(len(spec["labels"]))
    # antialiased=False keeps bar pixels an exact colour so the pixel verifier can segment them.
    ax.bar(x, spec["values"], width=0.6, color=np_rgb(st["bar"]), antialiased=False, linewidth=0, zorder=3)
    ax.set_xticks(x, spec["labels"], fontfamily=MPL_FONTS[st["font"]], fontsize=10)
    ax.set_ylim(0, 100)
    ax.set_title(spec["title"], fontfamily=MPL_FONTS[st["font"]], fontsize=12)
    if st["grid"] != "none":
        ax.grid(True, axis="y" if st["grid"] == "y" else "both", color="#cccccc", zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.canvas.draw()
    return Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())


def np_rgb(c):
    return tuple(v / 255 for v in c)


def solve2(spec: dict) -> str:
    """Independent solver: sort pairs instead of argmax."""
    return sorted(zip(spec["values"], spec["labels"]), reverse=True)[0][1]


def pixel_check(task: Task) -> list[str]:
    """Measure bars from pixels alone; they must reproduce the data and be resolvable."""
    a = np.asarray(task.master).astype(int)
    col = np.array(STYLES[task.style]["bar"])
    mask = (np.abs(a - col).max(axis=2) <= 6).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    bars = sorted((s for s in stats[1:] if s[cv2.CC_STAT_AREA] > 30), key=lambda s: s[cv2.CC_STAT_LEFT])
    vals = task.spec["values"]
    if len(bars) != len(vals):
        return [f"pixel: found {len(bars)} bars, expected {len(vals)}"]
    h = np.array([b[cv2.CC_STAT_HEIGHT] for b in bars], float)
    errs = []
    if int(np.argmax(h)) != int(np.argmax(vals)):
        errs.append("pixel: tallest measured bar is not the answer")
    hs = np.sort(h)
    if hs[-1] - hs[-2] < 1:
        errs.append(f"resolvability: top two bars differ by {hs[-1] - hs[-2]:.0f}px")
    fit = np.polyfit(vals, h, 1)
    if np.abs(np.polyval(fit, vals) - h).max() > 1.5:
        errs.append("pixel: bar heights not linear in values")
    return errs
