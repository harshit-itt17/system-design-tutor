"""Validated identifier types shared by request schemas."""

from collections.abc import Callable
from typing import Annotated

from pydantic import AfterValidator

from app.constants.auth import USERNAME_MAX_CHARS, USERNAME_MIN_CHARS
from app.utils.validators import is_valid_username


def _checked_by(is_valid: Callable[[str], bool], rule: str) -> AfterValidator:
    def validate(value: str) -> str:
        if not is_valid(value):
            raise ValueError(rule)
        return value

    return AfterValidator(validate)


Username = Annotated[
    str,
    _checked_by(
        is_valid_username,
        f"{USERNAME_MIN_CHARS}-{USERNAME_MAX_CHARS} characters: letters, digits, underscore, dot or hyphen",
    ),
]
