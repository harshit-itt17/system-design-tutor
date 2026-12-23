"""What the UI remembers between reruns (server-side Streamlit state; tokens never reach the browser)."""

import os
from collections.abc import MutableMapping
from typing import Any

import streamlit as st

from ui.api_client import ApiError, TutorApiClient

API_BASE_URL = os.environ.get("TUTOR_API_BASE_URL", "http://localhost:8000")
_USER_KEYS = ("token", "learner", "active_sessions", "active_conversations", "_client", "_client_token")
"""Everything tied to the signed-in user: cleared on sign-out so the next user starts clean."""


def client() -> TutorApiClient:
    """One HTTP client per browser session, rebuilt when the token changes (login/logout)."""
    token = st.session_state.get("token")
    cached = st.session_state.get("_client")
    if cached is None or st.session_state.get("_client_token") != token:
        cached = TutorApiClient(API_BASE_URL, token=token)
        st.session_state["_client"], st.session_state["_client_token"] = cached, token
    return cached


def sign_out(state: MutableMapping[str, Any] | None = None) -> None:
    """Forget the signed-in user, their open sessions and conversations, and the cached API client."""
    target = st.session_state if state is None else state
    for key in _USER_KEYS:
        target.pop(key, None)


def current_learner() -> dict[str, Any] | None:
    learner: dict[str, Any] | None = st.session_state.get("learner")
    return learner


def is_admin() -> bool:
    learner = current_learner()
    return bool(learner and learner.get("role") == "admin")


def show_error(error: ApiError) -> None:
    st.error(error.detail, icon=":material/error:")


def require_learner() -> dict[str, Any] | None:
    learner = current_learner()
    if learner is None:
        st.info("Sign in to begin.", icon=":material/person_search:")
    return learner
