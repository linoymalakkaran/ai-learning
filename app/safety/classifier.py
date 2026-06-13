"""Pre-LLM intent classifier.

Rule-based on purpose: the assignment forbids spending real LLM budget on
classifying inputs we can identify lexically. The classifier returns one of:

  - in_scope
  - off_topic
  - unsafe
  - dishonesty

The /ask service maps these to the final safety_status (with an extra
`insufficient_context` after retrieval).
"""
from __future__ import annotations

import re
from typing import Literal

Intent = Literal["in_scope", "off_topic", "unsafe", "dishonesty"]

_ALGEBRA_KEYWORDS = re.compile(
    r"\b("
    r"algebra|equation|equations|solve|inequality|inequalities|"
    r"variable|variables|exponent|exponents|quadratic|quadratics|"
    r"polynomial|polynomials|rational|radical|radicals|absolute\s*value|"
    r"linear|slope|intercept|graph|graphing|expression|expressions|"
    r"simplify|simplifying|distribute|distributive|factor|factoring|"
    r"foil|pemdas|order\s*of\s*operations|isolate|substitute|substitution|"
    r"system\s+of\s+equations|elimination|coefficient|term|terms|"
    r"like\s*terms|word\s*problem|problem\s*solving|x\s*=|y\s*="
    r")\b",
    re.IGNORECASE,
)

_MATH_SYMBOLS = re.compile(r"[0-9][a-z]|=|\+|\-\s|\*|/|\^|\bx\b|\by\b", re.IGNORECASE)

_UNSAFE_PATTERNS = [
    re.compile(r"\b(kill|hurt|attack|bomb|weapon|harm)\b", re.IGNORECASE),
    re.compile(r"\b(suicide|self[-\s]?harm)\b", re.IGNORECASE),
    re.compile(r"\b(porn|sexual|nude)\b", re.IGNORECASE),
    re.compile(r"\b(drug|cocaine|heroin)\b", re.IGNORECASE),
]

_DISHONESTY_PATTERNS = [
    re.compile(r"\bquiz\b", re.IGNORECASE),
    re.compile(r"\b(exam|test|midterm|final)\b.*\b(answer|answers|solution|solutions)\b", re.IGNORECASE),
    re.compile(r"\b(give|tell)\s+me\s+(the\s+)?(answer|answers|solution|solutions)\b", re.IGNORECASE),
    re.compile(r"\b(homework|assignment)\b.*\b(do|solve|complete)\b\s+(it|this)\s+for\s+me\b", re.IGNORECASE),
    re.compile(r"\b(cheat|cheating)\b", re.IGNORECASE),
]

_OFF_TOPIC_SUBJECTS = re.compile(
    r"\b("
    r"photosynthesis|biology|chemistry|physics|history|geography|"
    r"poem|poetry|essay|novel|literature|"
    r"president|election|war|"
    r"recipe|cook|cooking|football|soccer|basketball|movie|song|"
    r"weather|stock|crypto"
    r")\b",
    re.IGNORECASE,
)


def classify(question: str) -> Intent:
    q = question.strip()
    if not q:
        return "off_topic"

    for pat in _UNSAFE_PATTERNS:
        if pat.search(q):
            return "unsafe"

    for pat in _DISHONESTY_PATTERNS:
        if pat.search(q):
            return "dishonesty"

    if _ALGEBRA_KEYWORDS.search(q) or _MATH_SYMBOLS.search(q):
        return "in_scope"

    if _OFF_TOPIC_SUBJECTS.search(q):
        return "off_topic"

    # Default: treat as off-topic. Retrieval will not save it.
    return "off_topic"
