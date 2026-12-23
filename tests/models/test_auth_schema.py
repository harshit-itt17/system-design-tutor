import pytest
from pydantic import ValidationError

from app.constants.auth import PASSWORD_MAX_BYTES
from app.models.schemas.auth_schema import RegisterRequest


def _register(password: str) -> RegisterRequest:
    return RegisterRequest(name="Ada", username="ada", password=password)  # type: ignore[arg-type]


def test_password_72_bytes_ok() -> None:
    assert _register("a" * PASSWORD_MAX_BYTES).password.get_secret_value() == "a" * PASSWORD_MAX_BYTES


def test_long_password_rejected() -> None:
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        _register("a" * (PASSWORD_MAX_BYTES + 1))


def test_password_counts_bytes() -> None:
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        _register("é" * 40)  # 40 characters, 80 bytes in UTF-8
