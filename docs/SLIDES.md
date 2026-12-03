# Slide content (paste into the Hack2skill submission template)

**1 · Title**
Acuity: an eye exam for multimodal AI · Track 2, Visual Task Factory · solo · VS Kamalesh

**2 · Problem**
Vision models read invoices, tables and forms, but a benchmark score doesn't say *where* they stop seeing correctly. Teams
deploying document AI need the exact text size, table density and ink contrast at which a model becomes unreliable, at
their own scan quality.

**3 · Solution**
A factory of synthetic document and chart images, each with one difficulty dial and an answer that is verified, not just
generated. For each model we fit a psychometric curve (as in human vision testing) and report its breaking point with a
95% CI, next to a human on the same images.

**4 · What makes it different (USP)**
- Breaking points, not just accuracy
- Documents (invoices, financial tables, checkbox forms), Innodata's core domain, as well as the brief's bar charts
- An answer key verified by 4 independent checks: second solver, pixel measurement, OCR read-back, resolvability
- Controls that expose shortcuts: restyled and scan-degraded twins, counterfactuals, an image-free control, repeat runs
- No LLM judge (exact-match grading) · ₹0 to run (subscription CLIs, NIM free tier, local models)

**5 · Process flow**
Seed → generate data → render → verify (4 gates) → twins and counterfactual → ask models (tools disabled, audited) →
exact-match grade → fit breaking points and run controls → static report

**6 · Architecture and tech stack**
Python 3.12 · matplotlib and Pillow (rendering, bundled fonts for determinism) · OpenCV (pixel checks) · Tesseract
(OCR read-back) · SciPy (maximum-likelihood fit, bootstrap) · one model client for Claude Code CLI, Codex CLI, NVIDIA NIM
and Ollama · vanilla HTML/SVG report

**7 · Validation evidence**
- 671 verified tasks; 1 render rejected (logged)
- A from-scratch rebuild reproduces 671/671 image hashes
- 39 tests, including mutation tests (wrong keys, out-of-sync images and erased answers are all rejected) and grader fuzzing
- Image-free control at chance for every model (8–10% vs 8.9%)
- Codex tool use audited: web-search attempts were caught, voided and re-asked

**8 · Results** (the breaking-point table from the README)

**9 · Key findings**
- Mild scan degradation: Nemotron 120B tables 95% → 69%, though plain OCR still reads every answer
- A free 8B model (Qwen3-VL) has the sharpest perception (faint ticks 0.028, 3.8 px text) but breaks on dense tables
- Errors are confident one-digit misreads; GPT answers "None" on faint ticks
- Even at temperature 0, answers repeat only 90% of the time

**10 · Impact and next steps**
Acceptance tests and regression gates for document AI. Next: real-scan calibration, more dials (rotation, handwriting,
multi-page), and an adaptive staircase that finds thresholds with fewer calls.

**11 · Links**
GitHub repo · the report (`report/index.html`) · demo video
