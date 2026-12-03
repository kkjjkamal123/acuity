"""Human baseline: a blind, offline labelling page, and import of its answers as a 'model' run."""
from __future__ import annotations

import json
import random
from pathlib import Path

from .evaluate import load

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Acuity: human baseline</title>
<style>
 body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f6f6f4;color:#1d1d1f}
 main{max-width:980px;margin:0 auto;padding:24px}
 .bar{height:6px;background:#ddd;border-radius:3px;margin:8px 0 20px}.bar i{display:block;height:100%;background:#3b6fb6;border-radius:3px}
 .img{background:#fff;border:1px solid #ccc;padding:12px;overflow:auto;max-height:70vh}
 .img img{image-rendering:auto;display:block}
 .q{font-size:18px;font-weight:600;margin:18px 0 10px}
 button{font:inherit;padding:8px 14px;margin:4px 6px 4px 0;border:1px solid #999;border-radius:6px;background:#fff;cursor:pointer}
 button:focus-visible,input:focus-visible{outline:3px solid #3b6fb6;outline-offset:2px}
 input{font:inherit;padding:8px;width:220px;border:1px solid #999;border-radius:6px}
 .muted{color:#555;font-size:14px}
</style></head><body><main>
<h1>Acuity: human baseline</h1>
<p class="muted">Answer every item from the image alone. Don't zoom the browser (images are shown at their true pixel size).
If you are unsure, give your best guess. Progress is saved in this browser.</p>
<div id="app"></div></main>
<script>
const TASKS = __TASKS__;
const KEY = "acuity-human-v1";
let st = JSON.parse(localStorage.getItem(KEY) || '{"i":0,"answers":{}}'), t0 = performance.now();
const app = document.getElementById("app");
function save(){ localStorage.setItem(KEY, JSON.stringify(st)); }
function answer(v){
  const t = TASKS[st.i];
  st.answers[t.id] = {answer: v, ms: Math.round(performance.now() - t0)};
  st.i++; save(); render();
}
function download(){
  const blob = new Blob([JSON.stringify(st.answers, null, 1)], {type: "application/json"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "human_results.json"; a.click();
}
function render(){
  t0 = performance.now();
  if (st.i >= TASKS.length){
    app.innerHTML = `<h2>Done: ${TASKS.length} items. Thank you!</h2><button id="dl">Download results</button>
      <p class="muted">Then run: <code>uv run acuity human-import ~/Downloads/human_results.json --name YOURNAME</code></p>`;
    document.getElementById("dl").onclick = download; return;
  }
  const t = TASKS[st.i];
  app.innerHTML = `<div class="muted">Item ${st.i + 1} of ${TASKS.length}</div>
    <div class="bar"><i style="width:${100 * st.i / TASKS.length}%"></i></div>
    <div class="img"><img alt="Task image" src="img/${t.id}.png" onload="this.style.width=(this.naturalWidth)+'px'"></div>
    <div class="q" id="q"></div><div id="ctl"></div>`;
  document.getElementById("q").textContent = t.question;
  const ctl = document.getElementById("ctl");
  if (t.kind === "choice"){
    t.choices.forEach(c => { const b = document.createElement("button"); b.textContent = c; b.onclick = () => answer(c); ctl.appendChild(b); });
  } else {
    ctl.innerHTML = `<form id="f"><label for="v" class="muted">${t.kind === "number" ? "Number exactly as printed" : "Text exactly as printed"}</label><br>
      <input id="v" autocomplete="off" required> <button>Submit</button></form>`;
    const f = document.getElementById("f"); document.getElementById("v").focus();
    f.onsubmit = e => { e.preventDefault(); answer(document.getElementById("v").value.trim()); };
  }
}
render();
</script></body></html>
"""


def build(tasks_dir: str = "out", per_level: int = 3, seed: int = 0) -> Path:
    """Stratified sample of clean items (family x level x per_level), shuffled, answer keys stripped."""
    tasks = [t for t in load(Path(tasks_dir) / "tasks.jsonl") if t["variant"] == "clean"]
    picked, seen = [], {}
    for t in tasks:  # tasks.jsonl is sorted by id, so reps come in order
        k = (t["family"], t["knob"])
        if seen.get(k, 0) < per_level:
            seen[k] = seen.get(k, 0) + 1
            picked.append({"id": t["id"], "question": t["question"], "kind": t["kind"], "choices": t["choices"]})
    random.Random(seed).shuffle(picked)
    out = Path(tasks_dir) / "human.html"
    out.write_text(PAGE.replace("__TASKS__", json.dumps(picked)))
    return out


def import_answers(path: str, name: str, tasks_dir: str = "out", results_dir: str = "results") -> Path:
    tasks = {t["id"]: t for t in load(Path(tasks_dir) / "tasks.jsonl")}
    answers = json.loads(Path(path).read_text())
    out = Path(results_dir) / f"human_{name}__main.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for i, a in answers.items():
            if i in tasks:  # raw mirrors a model reply so the same grader applies
                f.write(json.dumps({"id": i, "sha256": tasks[i]["sha256"], "model": f"human:{name}", "tag": "main",
                                    "raw": json.dumps({"answer": a["answer"]}), "latency": a["ms"] / 1000}) + "\n")
    return out
