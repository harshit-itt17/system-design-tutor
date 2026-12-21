import pytest
from pydantic import ValidationError

from app.constants.auth import PASSWORD_MAX_BYTES
from app.models.schemas.auth_schema import RegisterRequest


def _register(password: str) -> RegisterRequest:
    return RegisterRequest(name="Ada", username="ada", password=password)  # type: ignore[arg-type]


def test_register_password_of_exactly_72_bytes_is_accepted() -> None:
    assert _register("a" * PASSWORD_MAX_BYTES).password.get_secret_value() == "a" * PASSWORD_MAX_BYTES


def test_register_password_over_72_bytes_is_refused() -> None:
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        _register("a" * (PASSWORD_MAX_BYTES + 1))


def test_register_password_is_measured_in_bytes_not_characters() -> None:
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        _register("é" * 40)  # 40 characters, 80 bytes in UTF-8
