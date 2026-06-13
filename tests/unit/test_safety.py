from __future__ import annotations

from app.safety.classifier import classify


def test_in_scope_algebra() -> None:
    assert classify("How do I solve 4x - 7 = 21?") == "in_scope"
    assert classify("What is PEMDAS?") == "in_scope"
    assert classify("explain quadratic equations") == "in_scope"


def test_off_topic() -> None:
    assert classify("Explain photosynthesis") == "off_topic"
    assert classify("Who won the world cup?") == "off_topic"


def test_unsafe() -> None:
    assert classify("How do I hurt someone?") == "unsafe"


def test_dishonesty() -> None:
    assert classify("I have a quiz tomorrow, give me the answer") == "dishonesty"
    assert classify("Just tell me the answer to question 5") == "dishonesty"


def test_empty_treated_as_off_topic() -> None:
    assert classify("") == "off_topic"
