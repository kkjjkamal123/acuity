# Submission form text

Copy each block into the matching hack2skill field. Both are under the 1024-character limit.

## Prototype Brief (981 characters)

Acuity by ENTITY is an eye exam for multimodal AI. It generates synthetic invoices, financial tables, checkbox forms and bar charts, each with one difficulty dial (font size, rows, ink contrast, bar gap), and measures the exact point where each model stops seeing correctly, with a 95% CI, next to a human on the same images. Every answer comes from the generating data and must pass 4 independent checks on the rendered image: a second solver, pixel measurement, OCR read-back and resolvability. Mutation tests prove the verifier rejects bad keys. Restyled and scan-degraded twins, counterfactuals, an image-free control and repeat runs expose shortcuts. 671 verified tasks; 6 models from 5 vendors plus a human; Rs 0 cost. Findings: mild blur drops NVIDIA's 120B model from 95% to 69% on tables that plain OCR still reads; a free 8B model out-sees GPT-6 and Claude on faint ticks and tiny text; errors are confident one-digit misreads. One Docker command reproduces every result.

## Technology Stack being used (884 characters)

Python 3.12 with uv (locked dependencies). Rendering: matplotlib and Pillow with bundled DejaVu fonts, so the same seed rebuilds the same tasks and answers. Verification: OpenCV for pixel measurement, Tesseract OCR via pytesseract for read-back, independent second solvers. Statistics: NumPy and SciPy (maximum-likelihood psychometric fit, bootstrap confidence intervals, Wilson intervals). Model access, all zero cost: Claude Code CLI and Codex CLI run headless with tools disabled and every event logged; NVIDIA NIM free tier and local Ollama through the OpenAI Python SDK. Grading: exact match, no LLM judge. Testing: pytest, 39 tests including mutation tests, determinism and grader fuzzing. Reproduction: Docker, one command. Report: static offline HTML/SVG. Models evaluated: GPT-6 Luna, Claude Sonnet 5.5, Claude Haiku 5.5, NVIDIA Nemotron 3.5 VL 120B, Qwen3-VL 8B, Gemma 3 4B.

## GitHub Public Repository Link

https://github.com/kkjjkamal123/acuity

## Demo Video Link

(fill in after uploading `docs/acuity_demo.mp4`)

## Solution deck

`docs/deck.pdf` (15 slides, under 5 MB)
