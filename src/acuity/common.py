"""Shared task record, fonts, styles and seeding."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field, fields
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageFont

FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
# Bundled with matplotlib, so renders are identical on every machine.
FONT_FILES = {"sans": "DejaVuSans.ttf", "serif": "DejaVuSerif.ttf", "mono": "DejaVuSansMono.ttf"}
MPL_FONTS = {"sans": "DejaVu Sans", "serif": "DejaVu Serif", "mono": "DejaVu Sans Mono"}
SS = 4  # supersample factor for document master renders

# Render-level styles (answer-preserving): font family, paper/ink, chart palette, grid.
STYLES = [
    {"font": "sans", "paper": (255, 255, 255), "ink": (20, 20, 20), "bar": (76, 114, 176), "grid": "y"},
    {"font": "serif", "paper": (250, 246, 236), "ink": (25, 30, 60), "bar": (221, 132, 82), "grid": "none"},
    {"font": "mono", "paper": (244, 244, 244), "ink": (0, 0, 0), "bar": (85, 168, 104), "grid": "both"},
    {"font": "sans", "paper": (255, 253, 245), "ink": (40, 40, 40), "bar": (129, 114, 179), "grid": "none"},
]


def font(name: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONT_FILES[name]), px)


def rng_for(*parts: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(p) for p in parts]))


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def sha256(img: Image.Image) -> str:
    return hashlib.sha256(png_bytes(img)).hexdigest()


@dataclass
class Task:
    family: str
    seed: int
    knob: float
    knob_name: str
    question: str
    answer: str | float
    kind: str  # choice | number | text
    spec: dict
    choices: list[str] | None = None
    tol: float = 0.0
    ocr_tokens: list[str] = field(default_factory=list)  # tokens the answer depends on; must be legible
    id: str = ""
    group: str = ""
    variant: str = "clean"  # clean | twinN | counterfactual
    style: int = 0
    nuisance: dict = field(default_factory=dict)
    sha256: str = ""
    image: Image.Image | None = field(default=None, repr=False)  # delivered image
    master: Image.Image | None = field(default=None, repr=False)  # verified, pre-degradation render

    def record(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name not in ("image", "master")}
