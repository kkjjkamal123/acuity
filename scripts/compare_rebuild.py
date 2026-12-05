"""Compare a fresh `acuity generate` with the committed task set.

Pass = the same verified task set (same rejections) with identical answers. Image identity is reported as well:
byte-identical on the platform that made the reference (macOS arm64); on other OSes PNG compression and glyph
anti-aliasing differ slightly, so image bytes (and some text pixels) change while every answer stays the same, and
a different Tesseract build may flip `degraded_ocr_ok` (can plain OCR still read a degraded twin?) on borderline twins.
"""
import json
from collections import Counter
import sys
from pathlib import Path

ref_dir, new_dir = Path(sys.argv[1]), Path(sys.argv[2])
load = lambda d: {t["id"]: t for t in map(json.loads, open(d / "tasks.jsonl"))}
ref, new = load(ref_dir), load(new_dir)
both = ref.keys() & new.keys()
answers = sum(ref[i]["answer"] == new[i]["answer"] for i in both)
data = sum(ref[i]["spec"] == new[i]["spec"] for i in both)
fields = Counter(k for i in both for k in ref[i]["spec"].keys() | new[i]["spec"].keys()
                 if ref[i]["spec"].get(k) != new[i]["spec"].get(k))
files = sum(ref[i]["sha256"] == new[i]["sha256"] for i in both)
print(f"task set:  {len(both)} shared, {len(new.keys() - ref.keys())} extra, {len(ref.keys() - new.keys())} missing")
print(f"answers:   {answers}/{len(ref)} identical")
print(f"data:      {data}/{len(ref)} identical specs" + (f"; differing fields: {dict(fields)}" if fields else ""))
print(f"images:    {files}/{len(ref)} byte-identical PNG files")
if (ref_dir / "img").is_dir() and files < len(both):
    import numpy as np
    from PIL import Image
    px = lambda d, i: np.asarray(Image.open(d / "img" / f"{i}.png").convert("RGB"))
    same = sum(np.array_equal(px(ref_dir, i), px(new_dir, i)) for i in both)
    print(f"pixels:    {same}/{len(both)} pixel-identical")
ok = len(both) == len(ref) == len(new) and answers == len(ref)
print("PASS: same verified tasks, same answers" if ok else "FAIL")
sys.exit(0 if ok else 1)
