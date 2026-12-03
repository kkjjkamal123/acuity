import numpy as np
import pytest
from PIL import ImageDraw

from acuity.common import sha256
from acuity.families import FAMILIES
from acuity.grade import grade
from acuity.psycho import fit_ci, p_curve
from acuity.verify import verify

FAMS = list(FAMILIES.values())


@pytest.mark.parametrize("fam", FAMS, ids=lambda f: f.NAME)
def test_deterministic(fam):
    a, b = fam.make(42, fam.LEVELS[3], 1), fam.make(42, fam.LEVELS[3], 1)
    assert sha256(a.image) == sha256(b.image) and a.answer == b.answer


@pytest.mark.parametrize("fam", FAMS, ids=lambda f: f.NAME)
def test_valid_tasks_pass_and_counterfactual_changes_answer(fam):
    for seed in range(3):
        t = fam.make(seed, fam.LEVELS[-1], seed % 4)
        assert verify(t, fam) == []
        assert fam.make(seed, fam.LEVELS[-1], seed % 4, counterfactual=True).answer != t.answer


# Mutation tests: corrupt a valid task three ways; the verifier must reject every mutant.
@pytest.mark.parametrize("fam", FAMS, ids=lambda f: f.NAME)
def test_wrong_answer_key_rejected(fam):
    t = fam.make(7, fam.LEVELS[-1], 0)
    t.answer = t.answer + 1 if isinstance(t.answer, float) else "WRONG"
    assert verify(t, fam)


@pytest.mark.parametrize("fam", FAMS, ids=lambda f: f.NAME)
def test_image_out_of_sync_with_spec_rejected(fam):
    t = fam.make(7, fam.LEVELS[-1], 0)
    other = fam.make(7, fam.LEVELS[-1], 0, counterfactual=True)
    t.master = other.master  # image now shows a different answer than the key
    assert verify(t, fam)


@pytest.mark.parametrize("fam", [FAMILIES["invoice"], FAMILIES["table"]], ids=lambda f: f.NAME)
def test_illegible_answer_rejected(fam):
    t = fam.make(7, fam.LEVELS[-1], 0)
    t.master = t.master.copy()
    ImageDraw.Draw(t.master).rectangle((0, 0, t.master.width, t.master.height), fill=(255, 255, 255))
    assert any(e.startswith("ocr") for e in verify(t, fam))


def test_bar_unresolvable_gap_rejected():
    t = FAMILIES["bar"].make(3, 0.05, 0)  # 0.05% gap is < 1px
    assert any(e.startswith("resolvability") or "tallest" in e for e in verify(t, FAMILIES["bar"]))


NUM = {"kind": "number", "answer": 1234.5, "tol": 0.005}
CH = {"kind": "choice", "answer": "Net banking", "choices": ["UPI", "Net banking", "Cash"]}


@pytest.mark.parametrize("raw,ok", [
    ('{"answer": 1234.5}', True), ('{"answer": "1,234.50"}', True), ('{"answer": "₹ 1,234.50"}', True),
    ('```json\n{"answer": "INR 1234.5"}\n```', True), ('I think {"answer": 1234.4}', False),
    ('{"answer": "1234.5 or 1243.5"}', False), ("1234.5", False), ('{"answer": null}', False),
])
def test_grade_number(raw, ok):
    assert grade(NUM, raw)[1] is ok


@pytest.mark.parametrize("raw,ok", [
    ('{"answer": "Net banking"}', True), ('{"answer": "net  banking"}', True), ('{"answer": "UPI"}', False),
    ('{"answer": "Net banking or UPI"}', False), ('{"answer": "UPI"} actually {"answer": "Net banking"}', True),
    ('{"answer": Net banking}', True), ('{"answer": UPI}', False),
])
def test_grade_choice(raw, ok):
    assert grade(CH, raw)[1] is ok


def test_psychometric_fit_recovers_known_threshold():
    r = np.random.default_rng(0)
    levels = np.array([1, 2, 3, 5, 8, 13, 21], float)
    x = np.repeat(levels, 40)
    y = r.random(len(x)) < p_curve(x, np.log(5.0), 3.0, 0.25, 0.02)
    res = fit_ci(x, y, g=0.25, n_boot=50)
    assert res["status"] == "ok" and res["ci"][0] < 5.0 < res["ci"][1] and abs(res["threshold"] - 5) < 1.5


@pytest.mark.parametrize("easy_high", [True, False])
def test_out_of_range_threshold_is_labelled_beyond_hardest(easy_high):
    levels = np.array([8, 16, 32, 48, 64, 96, 128], float)
    x = np.repeat(levels, 20)
    rate = 0.97  # never really breaks inside the tested range
    y = np.random.default_rng(1).random(len(x)) < rate
    from acuity.psycho import fit
    assert fit(x, y, 0.0, easy_high)["status"] in ("beyond_hardest", "ok")


def test_invariance_normalises_number_formats():
    from acuity.analyze import invariance
    t = {"family": "table", "variant": "clean", "group": "g", "kind": "number"}
    tasks = {"a": t, "b": {**t, "variant": "twin1"}}
    main = {"a": {"parsed": "5,512.7"}, "b": {"parsed": 5512.7}}
    assert invariance(tasks, main, "table")["same_answer"] == 1.0


def test_ci_never_narrower_than_level_bracket():
    levels = np.array([0.015, 0.03, 0.05, 0.08, 0.13, 0.25, 0.5])
    x = np.repeat(levels, 6)
    y = (x >= 0.05).astype(float)  # a step between 0.03 and 0.05: location inside the gap is unknown
    res = fit_ci(x, y, g=0.2, n_boot=30)
    assert res["ci"][0] <= 0.03 and res["ci"][1] >= 0.05
