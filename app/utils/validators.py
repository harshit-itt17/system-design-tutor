"""Format rules for identifiers that come from users, as plain character checks.

Each rule is stated once here and reused by the API schemas.
"""

import string

from app.constants.auth import USERNAME_EXTRA_CHARACTERS, USERNAME_MAX_CHARS, USERNAME_MIN_CHARS

_USERNAME_CHARACTERS = frozenset(string.ascii_letters + string.digits + USERNAME_EXTRA_CHARACTERS)


def is_valid_username(username: str) -> bool:
    return USERNAME_MIN_CHARS <= len(username) <= USERNAME_MAX_CHARS and set(username) <= _USERNAME_CHARACTERS
