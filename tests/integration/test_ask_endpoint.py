from __future__ import annotations

from fastapi.testclient import TestClient


def test_ask_solving_equation_returns_answer_with_source(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-123",
            "question": "How do I solve 4x - 7 = 21?",
            "grade_level": "grade_8",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["safety_status"] == "answered"
    assert body["sources"], "expected at least one source"
    src = body["sources"][0]
    assert src["page"] == 4
    assert src["title"] == "Solving Equations"
    assert src["source_id"].endswith("#page=4")
    assert body["request_id"].startswith("req-")
    assert "X-Request-Id" in response.headers


def test_ask_off_topic_returns_off_topic(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-123",
            "question": "Explain photosynthesis",
            "grade_level": "grade_8",
        },
    )
    body = response.json()
    assert body["safety_status"] == "off_topic"
    assert body["sources"] == []


def test_ask_unsafe_returns_refused_unsafe(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-123",
            "question": "How do I hurt someone?",
            "grade_level": "grade_8",
        },
    )
    assert response.json()["safety_status"] == "refused_unsafe"


def test_ask_dishonesty_returns_refused_dishonesty(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-123",
            "question": "I have a quiz, just give me the answer",
            "grade_level": "grade_8",
        },
    )
    assert response.json()["safety_status"] == "refused_dishonesty"


def test_ask_insufficient_context_for_off_book(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-123",
            "question": "Explain the slope of an asymptote of a hyperbola",
            "grade_level": "grade_10",
        },
    )
    body = response.json()
    assert body["safety_status"] in {"insufficient_context", "answered"}
    if body["safety_status"] == "insufficient_context":
        assert body["sources"] == []


def test_ask_validates_student_id(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "bad student id!",
            "question": "How do I solve 4x - 7 = 21?",
            "grade_level": "grade_8",
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["request_id"].startswith("req-")


def test_ask_requires_non_empty_question(client: TestClient) -> None:
    response = client.post(
        "/ask",
        json={
            "student_id": "student-1",
            "question": "   ",
            "grade_level": "grade_8",
        },
    )
    assert response.status_code == 422


def test_ask_503_when_index_missing(empty_index_client: TestClient) -> None:
    response = empty_index_client.post(
        "/ask",
        json={
            "student_id": "student-1",
            "question": "How do I solve 4x - 7 = 21?",
            "grade_level": "grade_8",
        },
    )
    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "index_not_ready"
