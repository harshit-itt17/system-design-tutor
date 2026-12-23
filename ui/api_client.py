"""Thin HTTP client for the tutor API. The UI never touches the database directly."""

import json
from collections.abc import Iterator
from typing import Any

import httpx

ChatEvent = tuple[str, dict[str, Any]]
"""A server-sent event of a streamed chat reply: its name and its JSON payload."""


class ApiError(RuntimeError):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class TutorApiClient:
    def __init__(self, base_url: str, token: str | None = None, timeout_seconds: float = 180.0) -> None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self._client = httpx.Client(base_url=f"{base_url.rstrip('/')}/api/v1", headers=headers, timeout=timeout_seconds)

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    # --- auth ---
    def login(self, username: str, password: str) -> str:
        return str(
            self._request("POST", "/auth/login", json={"username": username, "password": password})["access_token"]
        )

    def register(self, name: str, username: str, password: str, teaching_style: str) -> dict[str, Any]:
        body = {"name": name, "username": username, "password": password, "teaching_style": teaching_style}
        return self._request("POST", "/auth/register", json=body)

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/auth/me")

    # --- learners ---
    def update_learner(self, student_id: int, teaching_style: str) -> dict[str, Any]:
        return self._request("PATCH", f"/learners/{student_id}", json={"teaching_style": teaching_style})

    def mastery(self, student_id: int) -> list[dict[str, Any]]:
        return self._request("GET", f"/learners/{student_id}/mastery")

    # --- sessions ---
    def list_sessions(self, student_id: int) -> list[dict[str, Any]]:
        return self._request("GET", f"/learners/{student_id}/sessions")

    def start_session(self, student_id: int, turn_budget: int) -> dict[str, Any]:
        return self._request("POST", f"/learners/{student_id}/sessions", json={"turn_budget": turn_budget})

    def get_session(self, student_id: int, session_id: str) -> dict[str, Any]:
        return self._request("GET", f"/learners/{student_id}/sessions/{session_id}")

    def answer(self, student_id: int, session_id: str, question_id: int, selected_index: int) -> dict[str, Any]:
        body = {"question_id": question_id, "selected_index": selected_index}
        return self._request("POST", f"/learners/{student_id}/sessions/{session_id}/answers", json=body)

    def chat(self, student_id: int, session_id: str, text: str) -> dict[str, Any]:
        return self._request("POST", f"/learners/{student_id}/sessions/{session_id}/messages", json={"text": text})

    def end_session(self, student_id: int, session_id: str) -> dict[str, Any]:
        return self._request("POST", f"/learners/{student_id}/sessions/{session_id}/end")

    # --- chat ---
    def list_conversations(self, student_id: int) -> list[dict[str, Any]]:
        return self._request("GET", f"/learners/{student_id}/conversations")

    def start_conversation(self, student_id: int) -> dict[str, Any]:
        return self._request("POST", f"/learners/{student_id}/conversations")

    def get_conversation(self, student_id: int, conversation_id: int) -> dict[str, Any]:
        return self._request("GET", f"/learners/{student_id}/conversations/{conversation_id}")

    def history(self, student_id: int, session_id: str) -> list[dict[str, Any]]:
        return self._request("GET", f"/learners/{student_id}/sessions/{session_id}/history")

    # --- curriculum & admin ---
    def concept_graph(self) -> dict[str, Any]:
        return self._request("GET", "/concepts/graph")

    def admin_curriculum(self) -> dict[str, Any]:
        return self._request("GET", "/admin/curriculum")

    def admin_questions(self) -> list[dict[str, Any]]:
        return self._request("GET", "/admin/questions")

    def set_status(self, kind: str, record_id: int, status: str) -> None:
        """kind: concepts, edges (active/retired) or questions (approved/rejected)."""
        self._request("POST", f"/admin/{kind}/{record_id}/status", json={"status": status})

    def generate_questions(self, concept_id: int, count: int) -> bool:
        """Queue question generation for a topic; False if a request for it is already waiting."""
        body = {"count": count}
        return bool(self._request("POST", f"/admin/concepts/{concept_id}/generated-questions", json=body)["queued"])

    def library(self) -> dict[str, Any]:
        return self._request("GET", "/admin/library")

    def upload_book(self, file_name: str, content: bytes, title: str) -> dict[str, Any]:
        files = {"file": (file_name, content, "application/octet-stream")}
        return self._request("POST", "/admin/books", files=files, data={"title": title})

    def remove_book(self, book_id: int) -> None:
        self._request("DELETE", f"/admin/books/{book_id}")

    def stream_chat_message(self, student_id: int, conversation_id: int, text: str) -> Iterator[ChatEvent]:
        """The reply as ("token", {"text": ...}) pieces, then ("done", {"conversation": ...})."""
        path = f"/learners/{student_id}/conversations/{conversation_id}/messages/stream"
        try:
            with self._client.stream("POST", path, json={"text": text}) as response:
                if response.is_error:
                    response.read()
                    self._raise_for(response)
                yield from _server_sent_events(response.iter_lines())
        except httpx.HTTPError as error:
            raise ApiError(0, f"Lost the connection to the tutor API ({error.__class__.__name__})") from error

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise ApiError(0, f"Cannot reach the tutor API ({error.__class__.__name__}). Is it running?") from error
        if response.is_error:
            self._raise_for(response)
        return response.json() if response.content else None

    @staticmethod
    def _raise_for(response: httpx.Response) -> None:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise ApiError(response.status_code, detail if isinstance(detail, str) else _validation_messages(detail))


def _validation_messages(detail: object) -> str:
    """FastAPI's 422 detail is a list of {loc, msg}: show the messages instead of a generic error."""
    if isinstance(detail, list):
        messages = [str(item.get("msg", "")) for item in detail if isinstance(item, dict)]
        return "; ".join(message for message in messages if message) or "Invalid request"
    return "Invalid request"


def _server_sent_events(lines: Iterator[str]) -> Iterator[ChatEvent]:
    """Server-sent events from response lines: "event: <name>", "data: <json>", then a blank line ends one."""
    name, payload = "", ""
    for line in lines:
        if line.startswith("event:"):
            name = line.removeprefix("event:").strip()
        elif line.startswith("data:"):
            payload = line.removeprefix("data:").strip()
        elif not line and name:
            yield name, json.loads(payload) if payload else {}
            name, payload = "", ""
