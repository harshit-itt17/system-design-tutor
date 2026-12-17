import pytest
from pydantic import SecretStr

from app.auth.auth_handler import AuthenticationError, create_access_token, decode_access_token
from app.auth.login_throttle import LoginThrottle
from app.auth.permissions import CurrentUser, PermissionDeniedError, ensure_admin, ensure_can_access_learner
from app.config.settings import Settings
from app.constants.auth import Role

SETTINGS = Settings(_env_file=None, jwt_secret_key=SecretStr("a-test-secret-that-is-long-enough-1234567890"))


def test_decode_access_token_round_trip_returns_identity() -> None:
    token = create_access_token(SETTINGS, student_id=7, role="learner")
    assert decode_access_token(SETTINGS, token) == (7, "learner")


def test_decode_access_token_wrong_secret_raises() -> None:
    other = Settings(_env_file=None, jwt_secret_key=SecretStr("another-secret-entirely-0987654321-abcdef"))
    with pytest.raises(AuthenticationError):
        decode_access_token(other, create_access_token(SETTINGS, 7, "learner"))


def test_decode_access_token_garbage_raises() -> None:
    with pytest.raises(AuthenticationError):
        decode_access_token(SETTINGS, "not-a-token")


def test_login_throttle_locks_after_max_failures_and_resets() -> None:
    throttle = LoginThrottle(max_failures=3)
    for _ in range(3):
        throttle.record_failure("asha")
    assert throttle.is_locked("asha")
    throttle.reset("asha")
    assert not throttle.is_locked("asha")


def test_ensure_can_access_learner_other_learner_is_denied() -> None:
    with pytest.raises(PermissionDeniedError):
        ensure_can_access_learner(CurrentUser(student_id=1, role=Role.LEARNER), student_id=2)


def test_ensure_can_access_learner_admin_is_allowed() -> None:
    ensure_can_access_learner(CurrentUser(student_id=1, role=Role.ADMIN), student_id=2)


def test_ensure_admin_learner_is_denied() -> None:
    with pytest.raises(PermissionDeniedError):
        ensure_admin(CurrentUser(student_id=1, role=Role.LEARNER))
