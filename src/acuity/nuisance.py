"""Answer-preserving degradations applied after verification: skew, blur, sensor noise, JPEG."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFilter


def sample(r: np.random.Generator) -> dict:
    return {"rot": round(float(r.uniform(-2, 2)), 2), "blur": float(r.choice([0, 0.4, 0.7])),
            "noise": float(r.choice([0, 2, 4])), "jpeg": int(r.choice([0, 85, 70]))}


def apply(img: Image.Image, n: dict, seed: int, paper=(255, 255, 255)) -> Image.Image:
    if not n:
        return img
    if n["rot"]:
        img = img.rotate(n["rot"], resample=Image.BICUBIC, expand=True, fillcolor=paper)
    if n["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(n["blur"]))
    if n["noise"]:
        a = np.asarray(img).astype(float) + np.random.default_rng(seed).normal(0, n["noise"], (img.height, img.width, 3))
        img = Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8))
    if n["jpeg"]:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=n["jpeg"])
        img = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
    return img
