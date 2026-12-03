"""Strict, deterministic grading of free-text model replies. No LLM judge."""
from __future__ import annotations

import json
import re

from .verify import norm


def extract(raw: str):
    """Last {"answer": ...} object in the reply; None if the model did not follow the format."""
    for m in reversed(re.findall(r"\{[^{}]*\"answer\"[^{}]*\}", raw or "", re.S)):
        try:
            return json.loads(m)["answer"]
        except (json.JSONDecodeError, KeyError):
            # Unquoted value like {"answer": Apex}: a format slip, not a perception error, so read it leniently.
            v = re.search(r"\"answer\"\s*:\s*\"?([^\"{}]*?)\"?\s*\}", m)
            if v and v.group(1).strip() and v.group(1).strip() != "null":
                return v.group(1).strip()
    return None


def to_number(v) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = re.sub(r"(?i)inr|rs\.?|crore|[₹$€£,\s]", "", str(v))
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def grade(task: dict, raw: str) -> tuple[object, bool]:
    """Returns (parsed answer, correct). Hedged or unparseable answers are wrong."""
    v = extract(raw)
    if v is None:
        return None, False
    if task["kind"] == "number":
        x = to_number(v)
        return x, x is not None and abs(x - float(task["answer"])) <= task["tol"]
    if task["kind"] == "choice":
        hits = [c for c in task["choices"] if norm(c) == norm(v)]
        return v, len(hits) == 1 and hits[0] == task["answer"]
    return v, norm(v) == norm(task["answer"])
