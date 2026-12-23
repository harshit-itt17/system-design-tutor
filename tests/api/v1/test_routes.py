"""The HTTP API end to end (real lifespan, Postgres checkpointer, background workers)."""

import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.v1.conftest import sign_in, sign_in_admin

pytestmark = pytest.mark.integration


def test_full_session_over_http(client: TestClient) -> None:
    headers, learner = sign_in(client, "httplearner")
    base = f"/api/v1/learners/{learner['id']}/sessions"
    view = client.post(base, json={"turn_budget": 6}, headers=headers).json()
    question = view["pending_question"]
    assert question and "correct_index" not in question

    view = client.post(
        f"{base}/{view['session_id']}/answers",
        json={"question_id": question["id"], "selected_index": 0},
        headers=headers,
    ).json()
    assert view["transcript"][-1]["kind"] in {"question", "lesson", "diagnosis", "plan"}

    view = client.post(f"{base}/{view['session_id']}/end", headers=headers).json()
    assert view["is_finished"]
    assert client.get(f"/api/v1/learners/{learner['id']}/mastery", headers=headers).status_code == 200


def test_security_headers_are_set(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_missing_token_is_401(client: TestClient) -> None:
    assert client.get("/api/v1/learners").status_code == 401


def test_learner_only_reaches_own_data(client: TestClient) -> None:
    headers, me = sign_in(client, "bea")
    assert me["role"] == "learner"
    assert client.get(f"/api/v1/learners/{me['id']}/mastery", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/curriculum", headers=headers).status_code == 403
    assert client.get(f"/api/v1/learners/{me['id'] + 1000}/mastery", headers=headers).status_code == 403


def test_bootstrap_admin_can_sign_in(client: TestClient) -> None:
    assert client.get("/api/v1/admin/curriculum", headers=sign_in_admin(client)).status_code == 200


def test_wrong_password_is_401(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert response.status_code == 401


BOOK_TITLE = "Notes on Scalable Systems"
BOOK = b"""# Notes on Scalable Systems
## Load balancing
A load balancer spreads incoming requests across a pool of servers so that no single server is overloaded.
## Caching
A cache keeps frequently read data in memory, so repeated reads skip the slower database entirely.
## Replication
Replication keeps a copy of the same data on several machines; a replica can serve reads if the leader fails.
"""


def _upload(client: TestClient, headers: dict[str, str], title: str, content: bytes, name: str = "book.md") -> Any:
    return client.post("/api/v1/admin/books", files={"file": (name, content)}, data={"title": title}, headers=headers)


def _wait_until_processed(client: TestClient, headers: dict[str, str], book_id: int) -> dict[str, Any]:
    """The book is checked and embedded by the background worker; poll the library until it is done."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        books = client.get("/api/v1/admin/library", headers=headers).json()["books"]
        book = next(book for book in books if book["id"] == book_id)
        if book["status"] in ("ready", "rejected"):
            return book
        time.sleep(0.2)
    raise AssertionError("the book was not processed in time")


def test_book_ready_then_removed(client: TestClient) -> None:
    headers = sign_in_admin(client)
    response = _upload(client, headers, BOOK_TITLE, BOOK)
    assert response.status_code == 202
    assert response.json()["status"] == "queued"

    book = _wait_until_processed(client, headers, response.json()["id"])
    assert book["status"] == "ready"
    assert book["passage_count"] >= 3

    assert client.delete(f"/api/v1/admin/books/{book['id']}", headers=headers).status_code == 204
    books = client.get("/api/v1/admin/library", headers=headers).json()["books"]
    assert all(other["id"] != book["id"] for other in books)


def test_duplicate_title_is_409(client: TestClient) -> None:
    headers = sign_in_admin(client)
    first = _upload(
        client, headers, "Duplicate Title Check", BOOK.replace(b"Notes on Scalable Systems", b"Duplicate Title Check")
    )
    assert first.status_code == 202
    try:
        second = _upload(client, headers, "duplicate  title-check", BOOK, name="other.md")
        assert second.status_code == 409
    finally:
        _wait_until_processed(client, headers, first.json()["id"])
        client.delete(f"/api/v1/admin/books/{first.json()['id']}", headers=headers)


@pytest.mark.parametrize("file_name", ["evil.exe", "book.epub", "book.docx"])
def test_unsupported_file_is_422(client: TestClient, file_name: str) -> None:
    response = _upload(client, sign_in_admin(client), BOOK_TITLE, b"MZ", name=file_name)
    assert response.status_code == 422


def test_empty_file_is_422(client: TestClient) -> None:
    assert _upload(client, sign_in_admin(client), BOOK_TITLE, b"").status_code == 422


@pytest.mark.parametrize("title", ["", "ab", "x" * 121])
def test_bad_title_length_is_422(client: TestClient, title: str) -> None:
    assert _upload(client, sign_in_admin(client), title, BOOK).status_code == 422


def test_upload_requires_sign_in(client: TestClient) -> None:
    response = client.post("/api/v1/admin/books", files={"file": ("b.md", BOOK)}, data={"title": BOOK_TITLE})
    assert response.status_code == 401


def test_learner_cannot_edit_books(client: TestClient) -> None:
    headers, _ = sign_in(client, "booklearner")
    assert _upload(client, headers, BOOK_TITLE, BOOK).status_code == 403
    assert client.delete("/api/v1/admin/books/1", headers=headers).status_code == 403


def test_remove_unknown_book_is_404(client: TestClient) -> None:
    assert client.delete("/api/v1/admin/books/999999", headers=sign_in_admin(client)).status_code == 404


def test_question_shows_difficulty(client: TestClient) -> None:
    headers, learner = sign_in(client, "difficultylearner")
    view = client.post(f"/api/v1/learners/{learner['id']}/sessions", json={"turn_budget": 6}, headers=headers).json()
    assert view["pending_question"]["difficulty"] in {"easy", "medium", "hard"}


def test_concepts_lists_all_topics(client: TestClient) -> None:
    headers, _ = sign_in(client, "topiclearner")
    concepts = client.get("/api/v1/concepts", headers=headers).json()
    assert len(concepts) == 10
    assert {"key", "name", "level", "description"} <= set(concepts[0])
