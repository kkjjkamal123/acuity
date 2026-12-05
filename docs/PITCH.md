# Pitch and demo script

## The 3-minute demo video

**0:00–0:20 · The hook** (on screen: an invoice at 10 px, then 4 px)
> "Every vision model can read this invoice. Most can read this one. So where exactly do they stop? Not a percentage:
> the exact font size. That's what an eye exam measures for people, and it's what Acuity measures for AI."

**0:20–0:50 · What it is** (on screen: four families, the difficulty dial on each)
> "Acuity generates synthetic invoices, financial tables, checkbox forms and charts. Each has one difficulty dial: font
> size, number of rows, ink contrast and bar gap. Every answer is known because we wrote the data before drawing it."

**0:50–1:20 · Why you can trust the answer key** (on screen: the verifier rejecting a mutant task)
> "But 'we generated it' isn't verification. Before any task ships, four independent checks must agree: a second solver,
> pixel measurement of the rendered image, OCR read-back, and a check that the difference is at least one pixel. We
> also test the verifier itself: wrong keys and erased answers are all rejected."

**1:20–1:50 · Live run** (terminal: `uv run acuity demo nim:nvidia/nemotron-3.5-super-vl-120b-a12b --family checkbox --level 1 --seed 3`;
this seed reproduces the "None" answer on a faint tick)
> "One command generates a brand-new task, verifies it, asks the model and grades it with exact match. No AI judge."

**1:50–2:40 · Findings** (on screen: the breaking-point table, then the degradation row)
> "Six models from five vendors, at zero cost. Frontier models read invoices down to about 4 px; a small local model fails
> at 5. On faint checkbox ticks, Claude Sonnet sees marks GPT misses, and GPT answers 'None': it decides the form is
> blank. The surprise: a free 8B model on a laptop, Qwen3-VL, out-sees all of them on faint ticks and tiny text,
> but loses dense tables past about 80 rows, where frontier models never fail. And the finding for anyone processing scans: NVIDIA's 120B model reads clean tables 95% correctly, but the *same*
> tables with slight blur and JPEG drop to 69%, even though plain OCR still reads every one."

**2:40–3:00 · Close**
> "Accuracy tells you whether a model is good. Acuity tells you where it breaks, compared with a human on the same
> images. Run it before you trust a model with your documents."

## The finale (5–7 minutes)

1. **The problem** (30 s). Benchmarks give one number. Document teams need to know where a model stops working, at their
   scan quality.
2. **The idea** (45 s). An eye exam. Psychometric curves are the standard method in human vision science, applied here to models.
3. **The factory** (90 s). Generate, verify, vary, ask, grade, fit. Show the verifier rejecting a mutant.
4. **Live demo** (60 s). `acuity demo` on a fresh seed. Ask a judge to pick the family and the level.
5. **Results** (90 s). The breaking-point table, the human row, scan degradation, and the gallery of one-digit errors.
6. **Why it's useful to Innodata** (45 s). Acceptance tests for document AI, regression gates on model upgrades, and a free
   way to run them (subscription CLIs, NIM free tier, local models).

## Likely judge questions

**"How do you know your answers are right?"**
The answer is computed from the data that drew the image, then four independent checks must pass on the rendered image:
a second solver, pixel measurement, OCR read-back and resolvability. Mutation tests prove the verifier rejects corrupted
tasks. The rejection log is in `out/rejections.jsonl`.

**"Couldn't a model pass by guessing?"**
Three controls. The image-free control scores at chance (about 9%) for every model, so the questions don't leak. Counterfactuals
change one value, so the answer must change. Twins restyle the image with the same answer, which catches models that key on
style.

**"Did GPT cheat by running code on the image?"**
We checked. Codex is an agent, so we disabled shell, browser, apps, web search and MCP, and logged every event. When it
had no image it *did* try web search, which we caught, voided and re-asked. Answers given with the image used no tools.

**"Your bar and table results say 'never failed'. Isn't the test too easy?"**
For frontier models, yes, and that is the finding: they resolve a 0.5% bar gap (about 2 px) and 128-row tables. The dial
does find a break for smaller models (Nemotron at 0.77%, Gemma at about 31 rows). Extending the dials is one line per family.

**"One human is not a baseline."**
Agreed, it is a calibration point, and we say so. It already shows two things: the human sees fainter ticks (0.021) than
any model, and makes the same one-digit slips models make. The labelling page is offline and blind, so adding people
takes 30 minutes each and no code.

**"Why only 6 trials per level?"**
Zero budget and subscription limits. The confidence intervals are honest about it: they are never narrower than the gap
between tested levels, and the method is resumable, so more trials only need more time.

**"Is this just synthetic?"**
Yes, deliberately: synthetic is what makes the answer key provably correct. The degradation twins (blur, skew, noise, JPEG)
model the scan pipeline. Adding real scans is the natural next step.

**"What does it cost to run?"**
Nothing. Claude and GPT run through their own CLIs on existing subscriptions, NVIDIA's model on the NIM free tier, and the
open models locally.
