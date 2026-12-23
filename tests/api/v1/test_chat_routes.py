"""The chat endpoints over HTTP: a multi-turn conversation, and per-learner access control."""

import pytest
from fastapi.testclient import TestClient

from tests.api.v1.conftest import sign_in

pytestmark = pytest.mark.integration


def test_chat_keeps_every_message(client: TestClient) -> None:
    headers, learner = sign_in(client, "chatlearner")
    base = f"/api/v1/learners/{learner['id']}/conversations"
    conversation = client.post(base, headers=headers).json()

    for question in ("What is latency?", "And throughput?", "Give me an example"):
        response = client.post(f"{base}/{conversation['id']}/messages", json={"text": question}, headers=headers)
        assert response.status_code == 200

    view = client.get(f"{base}/{conversation['id']}", headers=headers).json()
    assert len(view["messages"]) == 6
    assert view["title"] == "What is latency?"
    assert [c["id"] for c in client.get(base, headers=headers).json()] == [conversation["id"]]


def test_empty_message_rejected(client: TestClient) -> None:
    headers, learner = sign_in(client, "emptychat")
    base = f"/api/v1/learners/{learner['id']}/conversations"
    conversation = client.post(base, headers=headers).json()
    response = client.post(f"{base}/{conversation['id']}/messages", json={"text": ""}, headers=headers)
    assert response.status_code == 422


def test_other_learner_chat_hidden(client: TestClient) -> None:
    owner_headers, owner = sign_in(client, "chatowner")
    conversation = client.post(f"/api/v1/learners/{owner['id']}/conversations", headers=owner_headers).json()

    intruder_headers, intruder = sign_in(client, "chatintruder")
    other_learner_url = f"/api/v1/learners/{owner['id']}/conversations"
    own_url_other_conversation = f"/api/v1/learners/{intruder['id']}/conversations/{conversation['id']}"

    assert client.get(other_learner_url, headers=intruder_headers).status_code == 403
    assert client.get(own_url_other_conversation, headers=intruder_headers).status_code == 404


def test_stream_tokens_then_done(client: TestClient) -> None:
    headers, learner = sign_in(client, "ssechat")
    base = f"/api/v1/learners/{learner['id']}/conversations"
    conversation = client.post(base, headers=headers).json()

    response = client.post(
        f"{base}/{conversation['id']}/messages/stream", json={"text": "What is a cache?"}, headers=headers
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    frames = [frame for frame in response.text.split("\n\n") if frame]
    assert frames[0].startswith("event: token")
    assert frames[-1].startswith("event: done")
    assert '"role":"tutor"' in frames[-1]


def test_stream_unknown_chat_is_404(client: TestClient) -> None:
    headers, learner = sign_in(client, "ssestranger")
    url = f"/api/v1/learners/{learner['id']}/conversations/987654/messages/stream"
    assert client.post(url, json={"text": "Hello?"}, headers=headers).status_code == 404
