"""One-off: record degraded-twin OCR legibility for a task set generated before the pipeline did it."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

from acuity.common import Task
from acuity.verify import legible_after_degradation

out = Path(sys.argv[1] if len(sys.argv) > 1 else "out")


def check(t):
    img = Image.open(out / "img" / f"{t['id']}.png").convert("RGB")
    task = Task(t["family"], t["seed"], t["knob"], t["knob_name"], t["question"], t["answer"], t["kind"], t["spec"],
                ocr_tokens=t["ocr_tokens"], image=img)
    return t["id"], legible_after_degradation(task)


if __name__ == "__main__":
    tasks = [json.loads(l) for l in (out / "tasks.jsonl").read_text().splitlines()]
    with ProcessPoolExecutor(8) as ex:
        res = dict(ex.map(check, [t for t in tasks if t["nuisance"]], chunksize=4))
    for t in tasks:
        if t["id"] in res:
            t["spec"]["degraded_ocr_ok"] = res[t["id"]]
    (out / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks))
    print(f"{sum(res.values())}/{len(res)} degraded twins still OCR-legible")
