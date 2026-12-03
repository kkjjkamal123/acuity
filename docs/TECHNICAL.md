# Acuity: technical summary

## 1. Problem and approach

The brief asks for synthetic visual tasks with independently verified answers, and a framework that shows where multimodal
models succeed or struggle. A single accuracy number does not show *where* a model struggles. Acuity borrows the method
of an eye exam (psychophysics). Each task family has one continuous difficulty dial, and we measure the dial value at which
a reader stops being reliable. Readers are models or humans, and they get identical images.

The families are chosen for Innodata's core domain, document intelligence:

| Family | Dial | Why it matters |
|---|---|---|
| Invoice field reading | font size in pixels (10 → 3) | low-resolution scans, phone photos, thumbnails |
| Financial-table lookup | rows (8 → 128) | dense statements and reports |
| Checkbox forms | tick-mark ink contrast (0.5 → 0.015) | faint pencil, poor scans |
| Bar charts (the brief's example) | gap between the two tallest bars (5% → 0.5%) | chart reading at the limit of resolution |

## 2. Pipeline

1. **Generate** (`families/*.py`). A seed drives the data (values, names, layout), and the image is drawn from that data. Documents
   are rendered at 4× (tables at 2×) and downsampled, so the "master" render is crisp. Fonts are bundled
   with matplotlib, so renders are identical on every machine.
2. **Verify** (`verify.py`). A task ships only if all of these pass:
   - a second solver agrees with the spec answer
   - **pixel measurement**: bars are segmented by colour and their heights must reproduce the data's order and be linear in
     the values; checkbox boxes are found by contour detection and the darkest interior must be the answer
   - **OCR read-back**: Tesseract must read every token the answer depends on
   - **resolvability**: the top two bars must differ by at least 1 px
3. **Vary**. Each base item gets two *twins* (different font, colours and grid, plus skew ±2°, Gaussian blur ≤ 0.7 px, sensor
   noise, and JPEG 70–85) and one *counterfactual* (one value changed so the answer must change). For every twin, we record
   whether plain OCR can still read the answer after degradation.
4. **Ask** (`models.py`, `evaluate.py`). Prompts are identical, at temperature 0, and the reply must be JSON.
   - Subscription models run through their vendors' own CLIs.
   - Codex runs with shell, browser, apps, web search and MCP disabled, and every event is logged. Any tool-assisted answer
     is voided and asked again.
   - Results are stored per task and keyed by the image's SHA-256.
5. **Grade** (`grade.py`). Exact match after normalising number formats. A hedged answer ("A or B") is wrong. There is no LLM
   judge, and analysis re-grades from the raw replies.
6. **Analyse** (`psycho.py`, `analyze.py`).
   - **The breaking-point fit.** We fit p(x) = g + (1 − g − λ) / (1 + e^(−b(log x − a))) by maximum likelihood, with the
     guess rate g fixed at chance and the lapse λ ≤ 0.15.
   - **The breaking point** is the dial value halfway between chance and the ceiling. That is 75% correct on a
     two-option question.
   - **The 95% CI** comes from a 200-sample bootstrap. It is never narrower than the tested levels that bracket the breaking
     point, because a step between two levels cannot be located more precisely than that.

## 3. Results (seed 2026; 671 verified tasks; 1 render rejected; a from-scratch rebuild reproduces 671/671 image hashes)

**Breaking points** (beyond the stated level means the reader never broke within the tested range):

| Reader | Bar gap | Invoice font | Table rows | Faint tick (contrast) |
|---|---|---|---|---|
| GPT-6 Luna | beyond 0.5% | 4.1 px [4.0–5.3] | beyond 128 | 0.050 [0.03–0.053] |
| Claude Sonnet 5.5 | beyond 0.5% | 4.1 px [3.9–5] | beyond 128 | **0.039** [0.03–0.05] |
| Claude Haiku 5.5 | beyond 0.5% | 4.2 px [3.9–5] | beyond 128 | 0.083 [0.078–0.13] |
| Nemotron 3.5 VL 120B | 0.77% [0.54–1] | 3.9 px [3–4.05] | beyond 128 | 0.048 [0.03–0.051] |
| Gemma 3 4B (local) | flat ≈ 74% | 4.9 px [4–5.1] | **31 rows** [16–43] | 0.094 [0.068–0.13] |
| Qwen3-VL 8B instruct (local) | beyond 0.5% (98% overall) | **3.8 px** [3–4.3] | **81 rows** [61–133] | **0.028** [0.015–0.031] |
| Human | _pending_ | | | |

**Controls:**
- **Answer leakage.** The image-free control scores at chance for every model tested: Nemotron 8.3%, Qwen 8.3%, Claude Haiku
  8.9%, GPT 9.5% and Gemma 9.5%, against 8.9% chance. The questions cannot be answered without the image.
- **Raw perception isn't the same as model size.** The free 8B Qwen3-VL running on a laptop has the best perceptual
  thresholds of all six readers: it sees faint ticks at 0.028 contrast (Sonnet 0.039, GPT 0.050, 5/6 correct at 0.03
  where GPT got 1/6), and reads 3.8 px text. Frontier models are far ahead on dense tables (no break at 128 rows vs 81 for
  Qwen and 31 for Gemma). Choosing a model for document work therefore depends on *which* dial your documents stress.
- **Scan degradation, paired and limited to twins that plain OCR can still read.**
  - Nemotron: tables **95% → 69%** (84 pairs).
  - GPT-6: tables 100% → 93%.
  - Gemma: bars 74% → 67%.
  - Qwen: bars 98% → 89%, checkboxes 85% → 72%.

  The information is provably still in the image; the models just stop reading it reliably.
- **Counterfactual consistency** (correct on both the original and the changed version): GPT 80%, Claude Haiku 79%,
  Qwen 79%, Nemotron 78%, Gemma 42%.
- **Run-to-run stability.** Nemotron gives the identical answer on 90% of items across 3 runs at temperature 0, so any
  single-run benchmark score carries noise of about this size.

**What the failures look like (from the gallery):**
- On the easiest invoices (10 px), Claude Haiku read `INV-88889` as `INV-88789`.
- At 6–7 px, GPT-6 gave `INV-4437` for `INV-44437` and `4834.84` for `4836.84`.
- Below its breaking point, Gemma invents plausible amounts.
- On faint ticks, GPT-6 answers "None" (it decides the form is blank).

These are confident, one-character errors that a reviewer would not notice. That is the practical risk for document
automation.

## 4. Practical use

- **Acceptance testing.** Before deploying a vision model on documents, run Acuity's dials at your scan resolution. If your
  invoices arrive at an effective 5 px x-height, the table above says which models are already past their limit.
- **Regression gate.** Results are tied to image hashes and re-graded from raw replies, so a model upgrade can be compared
  item by item.
- **Extensible.** A new family is one file: `make(seed, knob, style, counterfactual)`, `solve2(spec)` and an optional
  `pixel_check`.

## 5. Limitations (honest)

- The images are synthetic, and degradation twins only approximate real scanning.
- Subscription models ran the 168 base items (6 per level) rather than every twin, to stay within plan limits. The CIs
  reflect the small n.
- Reasoning settings follow each product's default (GPT-6 via Codex at high reasoning effort; Claude with its default
  thinking). For Qwen3-VL we used the *instruct* build: the default *thinking* build spent the entire output budget on hidden
  reasoning and returned empty answers (those runs are archived in `results/archive/`).
- The bar and table dials do not reach the frontier models' limits. Their breaking points lie beyond the tested range, which
  is itself a finding, and a future version should extend the dials (more bars, smaller charts).
- The human baseline is a small sample (84 items per person).
