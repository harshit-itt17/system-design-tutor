"""An HTTP client over the real app (lifespan, Postgres checkpointer), plus sign-in helpers."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.main import app

ADMIN_PASSWORD = "admin-password-for-tests"  # noqa: S105


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, database_url: str, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("LLM_PROVIDER", "offline")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hashing")
    monkeypatch.setenv("JWT_SECRET_KEY", "integration-test-secret-key-0123456789abcdef")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", ADMIN_PASSWORD)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def sign_in(client: TestClient, username: str) -> tuple[dict[str, str], dict[str, Any]]:
    """Register (if new) and sign in a learner; returns their auth headers and profile."""
    password = f"{username}-password-1"
    client.post("/api/v1/auth/register", json={"name": username, "username": username, "password": password})
    return _login(client, username, password)


def sign_in_admin(client: TestClient) -> dict[str, str]:
    headers, _ = _login(client, "admin", ADMIN_PASSWORD)
    return headers


def _login(client: TestClient, username: str, password: str) -> tuple[dict[str, str], dict[str, Any]]:
    token = client.post("/api/v1/auth/login", json={"username": username, "password": password}).json()
    headers = {"Authorization": f"Bearer {token['access_token']}"}
    return headers, client.get("/api/v1/auth/me", headers=headers).json()
