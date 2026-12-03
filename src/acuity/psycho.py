"""Psychometric function fit: p(x) = g + (1 - g - l) / (1 + exp(-b (log x - a))).

Threshold = the knob value halfway between chance (g) and ceiling (1 - l); for 2-choice tasks that is 75%.
Method of constant stimuli (fixed knob levels), so trials can run in parallel; CI by bootstrap over trials.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize


def p_curve(x, a, b, g, l):
    return g + (1 - g - l) / (1 + np.exp(-b * (np.log(x) - a)))


def fit(x, y, g: float, easy_high: bool = True) -> dict | None:
    x, y = np.asarray(x, float), np.asarray(y, float)
    lx = np.log(x)
    sign = 1 if easy_high else -1

    def nll(th):
        a, lb, l = th
        p = np.clip(p_curve(x, a, sign * np.exp(lb), g, l), 1e-6, 1 - 1e-6)
        return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))

    best = None
    for a0 in np.linspace(lx.min(), lx.max(), 5):  # multi-start: the likelihood is not convex
        r = minimize(nll, [a0, 1.0, 0.02], method="L-BFGS-B",
                     bounds=[(lx.min() - 2, lx.max() + 2), (-3, 4), (0, 0.15)])
        if best is None or r.fun < best.fun:
            best = r
    a, lb, l = best.x
    # Threshold outside the tested range is reported as a bound, not a value.
    # Outside the tested range: beyond_hardest = never broke within it; before_easiest = failed even at the easiest.
    status = "ok" if lx.min() <= a <= lx.max() else \
        ("beyond_hardest" if (a < lx.min()) == easy_high else "before_easiest")
    return {"threshold": float(np.exp(a)), "slope": float(sign * np.exp(lb)), "lapse": float(l), "guess": g,
            "status": status}


def fit_ci(x, y, g: float, easy_high: bool = True, n_boot: int = 200, seed: int = 0) -> dict:
    res = fit(x, y, g, easy_high)
    x, y = np.asarray(x, float), np.asarray(y, float)
    r = np.random.default_rng(seed)
    th = []
    for _ in range(n_boot):
        i = r.integers(0, len(x), len(x))
        th.append(fit(x[i], y[i], g, easy_high)["threshold"])
    lo, hi = float(np.percentile(th, 2.5)), float(np.percentile(th, 97.5))
    if res["status"] == "ok":
        # Trials sit only at fixed levels, so the threshold cannot be located more finely than the tested levels
        # that bracket it: never report a CI narrower than that bracket.
        levels = np.unique(x)
        below, above = levels[levels <= res["threshold"]], levels[levels >= res["threshold"]]
        lo = min(lo, float(below.max()) if below.size else lo)
        hi = max(hi, float(above.min()) if above.size else hi)
    res["ci"] = [lo, hi]
    return res
