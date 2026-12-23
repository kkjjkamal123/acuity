# Acuity by ENTITY: an eye exam for multimodal AI

**Innodata AI Hackathon 2026, Track 2: Visual Task Factory**

Vision models read invoices, tables, forms and charts. Acuity finds out **how small, how dense, how faint and how close
things can get before a model stops seeing them correctly**, the way an optometrist finds the smallest line you can read.
It does this on synthetic document and chart images whose answers are known by construction and then independently
verified, and it puts each model's breaking point next to a human's on the same images.

**Submission materials:** [solution deck](docs/deck.pdf) · [technical write-up](docs/TECHNICAL.md) ·
[demo video](docs/acuity_demo.mp4) · [interactive report](report/index.html) (open locally) · [pitch and Q&A](docs/PITCH.md)

```
generate (seeded) ──► verify (4 independent checks) ──► degrade (twins) ──► ask models ──► grade (exact) ──► fit breaking points ──► report
```

## What makes it different

| | |
|---|---|
| **Breaking points, not just accuracy** | Every task family has one continuous difficulty dial. We fit a psychometric curve per model and report the dial value where it breaks, with a bootstrap 95% CI. |
| **Human baseline on the same images** | A blind, offline labelling page; the human's answers go through the same grader and curve fit. |
| **Documents, not just charts** | Invoices, financial tables and checkbox forms, which is the work Innodata's document-intelligence customers actually do. |
| **Answers that are verified, not assumed** | Each answer comes from the generating data, then must survive a second solver, pixel measurement, OCR read-back and a resolvability gate. |
| **Controls that expose shortcuts** | Restyled and degraded twins (same answer), counterfactuals (answer must change), an image-free control (must score at chance), repeat runs. |
| **₹0 to run** | Subscription CLIs (Claude Code, Codex), the NVIDIA NIM free tier and local Ollama. No paid API needed. |

## Task families

| Family | Question | Difficulty dial (harder →) |
|---|---|---|
| Bar chart | Which bar is tallest? (the brief's example, extended) | gap between the two tallest bars: 5% → 0.5% |
| Invoice | Line-item amount, invoice number or total | font size: 10 px → 3 px |
| Financial table | Value of metric X for company Y | rows: 8 → 128 |
| Checkbox form | Which option is ticked? | tick-mark ink contrast: 0.5 → 0.015 |

Each family × 7 levels × 6 seeds = 168 base items, and each gets 2 restyled/degraded twins and 1 counterfactual. That makes **671
verified tasks** for seed 2026. The set rebuilds from the seed: same tasks and answers everywhere, byte-identical images on the same platform (`sha256` is stored per image).

## Quick check for judges (Docker, no API keys)

```bash
docker build -t acuity . && docker run --rm acuity
```

This runs the 39 tests, rebuilds all 671 tasks from seed 2026 and checks the task set and every answer against the committed set, then
re-grades the committed model replies and rebuilds the report. It takes about 10 minutes (OCR verification of every
render is slower inside Docker; natively it takes 1–4 minutes). Logs go to `evidence/`; add
`-v "$PWD/evidence:/app/evidence"` to keep them. The committed `evidence/` holds the logs from our own runs, including
`docker_run.log`. The same steps without Docker:
`sh scripts/reproduce.sh`.

## Setup

```bash
brew install tesseract uv           # OCR used by the verifier; uv for Python
uv sync
uv run pytest -q                    # 39 tests
uv run acuity generate --seed 2026 --out rebuild   # ~1-4 min -> rebuild/tasks.jsonl, rebuild/img/, rebuild/rejections.jsonl
uv run python scripts/compare_rebuild.py out rebuild   # same tasks and answers as the committed set?
```

Model access (all free; use any subset):

| Provider spec | How |
|---|---|
| `claude:haiku`, `claude:sonnet` | Claude Code CLI logged in to a Claude subscription. The image goes in-line with tools disabled and a minimal system prompt. |
| `codex:<model>` | Codex CLI logged in to ChatGPT. Shell, browser, apps and image-viewer tools are **disabled**, and every event is logged; any tool use voids the answer. |
| `nim:<model>` | `NVIDIA_API_KEY=...` in `.env` (free key from build.nvidia.com) |
| `ollama:<model>` | local Ollama, e.g. `ollama pull qwen3-vl:8b-instruct` |

```bash
uv run acuity eval nim:nvidia/nemotron-3.5-super-vl-120b-a12b          # all tasks
uv run acuity eval claude:haiku --variant clean                         # the 168-item core
uv run acuity eval ollama:gemma3:4b --blind                             # image-free control
uv run acuity eval nim:... --variant clean --repeat 1                   # repeat run for variance
uv run acuity human            # out/human.html: blind human baseline (84 items, ~30 min)
uv run acuity human-import ~/Downloads/human_results.json --name alice
uv run acuity analyze          # results/summary.json
uv run acuity report           # report/index.html (static, offline)
```

The task images are not in git (152 MB). On a fresh clone, run `generate` as above and add
`--tasks rebuild --results my_results` to these commands.

Runs are resumable and tied to each image's hash, so a rerun only asks what is missing or changed.

## Validation evidence

- **4 independent gates before a task ships** (`src/acuity/verify.py`, family `pixel_check`s):
  1. Spec truth, plus a second solver written differently (for example, invoice amounts recomputed from quantity × unit price).
  2. Pixel measurement. Bar heights are segmented from the rendered PNG and must reproduce the data's order and proportions.
     Checkbox ticks are found by contour detection and must sit in the answer's box.
  3. OCR read-back. Tesseract must read every token the answer depends on.
  4. Resolvability. Bars whose top two differ by < 1 px are rejected as unanswerable.
- **Rejection log**: `out/rejections.jsonl` (1 of 672 rejected for seed 2026).
- **Degraded twins are OCR-audited too**: we record whether plain Tesseract can still read the answer after
  blur/JPEG/skew/noise, and the degradation metric only uses twins where it can.
- **Mutation tests** (`tests/`): wrong answer keys, images out of sync with their keys, and erased answers are all
  rejected by the verifier. See it live: `uv run python scripts/mutation_demo.py`.
- **Grader fuzzing**: currency symbols, thousands separators, code fences, unquoted JSON, and hedged answers ("A or B" is wrong).
- **Image-free control**: the same questions with no image must score at chance, or the questions leak the answer.
- **Logs**: `evidence/` holds the pytest log, generation timing, the rebuild check and the analysis output.
  [`docs/TECHNICAL.md`](docs/TECHNICAL.md) section 10 lists every problem found during the build and its fix.
- **Determinism**: same seed, same tasks and answers. On macOS a from-scratch rebuild reproduced 671/671 image files byte for byte; in
  Docker (Linux) the task set and all 671 answers are identical, while PNG bytes and some glyph anti-aliasing differ (different
  compression and font rasteriser builds), and 8 degraded twins flip the "plain OCR can still read it" flag (different Tesseract
  build). Results are keyed to the committed `out/tasks.jsonl`, so analysis works everywhere; analysis re-grades from the raw replies, so grader fixes never need new API calls.

## Results

Six models from five vendors (OpenAI, Anthropic, NVIDIA, Alibaba, Google), plus a human, ₹0 total cost. Open `report/index.html` for the full picture (breaking-point table,
curves, controls and a gallery of mistakes); [`docs/TECHNICAL.md`](docs/TECHNICAL.md) has the method and every number.

| Reader | Invoice font | Table rows | Faint tick | Bar gap |
|---|---|---|---|---|
| GPT-6 Luna | 4.1 px | beyond 128 | 0.050 | beyond 0.5% |
| Claude Sonnet 5.5 | 4.1 px | beyond 128 | 0.039 | beyond 0.5% |
| Claude Haiku 5.5 | 4.2 px | beyond 128 | 0.083 | beyond 0.5% |
| Nemotron 3.5 VL 120B | 3.9 px | beyond 128 | 0.048 | 0.77% |
| Qwen3-VL 8B (local) | **3.8 px** | 81 | **0.028** | beyond 0.5% |
| Gemma 3 4B (local) | 4.9 px | 31 | 0.094 | flat ≈ 74% |
| **Human** (1 person, 43 items) | ≈5 px | beyond 128 | **0.021** | beyond 0.5% |

- **Scans break table reading.** On the same 84 tables, Nemotron drops from 95% to 69% under mild blur, skew or JPEG,
  although plain OCR still reads every answer.
- **Small is not blind.** The free 8B Qwen3-VL has the sharpest perception of all six, but loses dense tables.
- **The errors are dangerous ones.** They are confident, one-digit misreads (`INV-88889` read as `INV-88789`), and on faint
  ticks GPT says "None".
- **Humans make the same errors.** The human misread `25,016.26` as `25,616.26` at 4 px and swapped digits in a dense
  table, but saw fainter ticks than any model (0.021).
- **No leakage, measured noise.** With no image, every model tested (five of the six) scores at chance (about 9%). Even at
  temperature 0, Nemotron repeats the same answer on only 90% of items.

## Repository map

```
src/acuity/families/   bar.py invoice.py table.py checkbox.py   one generator + independent checks each
src/acuity/            verify.py nuisance.py pipeline.py         verified generation
                       models.py evaluate.py grade.py             asking and exact grading
                       psycho.py analyze.py report.py human.py    breaking points, controls, report, human baseline
samples/               16 example tasks (one group per family: clean, two twins, counterfactual)
results/               raw model replies (JSONL, incl. the human run), summary.json
evidence/              logs from scripts/reproduce.sh
docs/                  TECHNICAL.md (write-up), PITCH.md, deck.pdf, demo video
report/                the static report
```

## Limitations

- Synthetic images only. They are realistic but clean, so real scans add variation that the degradation twins only approximate.
- The subscription models (Claude, GPT) ran the 168-item core rather than every twin, to stay within plan limits.
- Psychometric fits use 6 trials per level per model. The CIs are honest about this and are wide where data is thin.
- The table family's second solver is a lookup over the same data, so for tables the OCR read-back carries most of the
  independence.
