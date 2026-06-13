from __future__ import annotations

from app.ingest.parser import normalize


def test_normalize_collapses_whitespace() -> None:
    raw = "Solve  4x  -  7   =   21\n\n\n\nNext line"
    out = normalize(raw)
    assert "  " not in out
    assert "\n\n\n" not in out
    assert "Solve 4x - 7 = 21" in out


def test_normalize_handles_crlf() -> None:
    raw = "line one\r\nline two\r"
    assert normalize(raw) == "line one\nline two"


def test_normalize_empty() -> None:
    assert normalize("") == ""
