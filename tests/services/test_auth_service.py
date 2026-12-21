"""AuthService against Postgres: sign-in, lockout and the bootstrap admin."""

import uuid

import pytest
from pydantic import SecretStr

from app.auth.auth_handler import AuthenticationError, decode_access_token
from app.auth.login_throttle import LoginThrottle
from app.config.settings import Settings
from app.constants.auth import LOGIN_MAX_FAILURES, Role
from app.constants.tutoring import TeachingStyle
from app.core.container import Container
from app.services.auth_service import AuthService

pytestmark = pytest.mark.integration

PASSWORD = SecretStr("correct-horse-battery")


@pytest.fixture
def auth(container: Container, settings: Settings) -> AuthService:
    return AuthService(settings, container.learners, LoginThrottle())


def _new_learner(auth: AuthService) -> str:
    username = f"learner_{uuid.uuid4().hex[:8]}"
    auth.register("Test Learner", username, PASSWORD, TeachingStyle.EXAMPLE_FIRST)
    return username


def test_login_correct_password_returns_a_token_for_that_learner(auth: AuthService, settings: Settings) -> None:
    username = _new_learner(auth)

    student_id, role = decode_access_token(settings, auth.login(username, PASSWORD))

    assert role == Role.LEARNER and student_id > 0


def test_login_unknown_username_and_wrong_password_give_the_same_error(auth: AuthService) -> None:
    username = _new_learner(auth)

    with pytest.raises(AuthenticationError) as wrong_password:
        auth.login(username, SecretStr("not-the-password"))
    with pytest.raises(AuthenticationError) as unknown_user:
        auth.login("nobody_by_this_name", PASSWORD)

    assert str(wrong_password.value) == str(unknown_user.value)


def test_login_locks_after_max_failures_even_with_the_right_password(auth: AuthService) -> None:
    username = _new_learner(auth)
    for _ in range(LOGIN_MAX_FAILURES):
        with pytest.raises(AuthenticationError):
            auth.login(username, SecretStr("not-the-password"))

    with pytest.raises(AuthenticationError, match="Too many failed attempts"):
        auth.login(username, PASSWORD)


def test_ensure_bootstrap_admin_creates_the_admin_once(container: Container, settings: Settings) -> None:
    username = f"admin_{uuid.uuid4().hex[:8]}"
    configured = settings.model_copy(
        update={"bootstrap_admin_username": username, "bootstrap_admin_password": PASSWORD}
    )
    auth = AuthService(configured, container.learners, LoginThrottle())

    auth.ensure_bootstrap_admin()
    first = container.learners.find_by_username(username)
    auth.ensure_bootstrap_admin()  # a second start-up must not create or change anything
    second = container.learners.find_by_username(username)

    assert first is not None and second is not None
    assert first.id == second.id and first.role == Role.ADMIN
    assert auth.login(username, PASSWORD)
