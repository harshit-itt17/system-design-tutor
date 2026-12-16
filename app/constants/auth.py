"""Roles and token lifetime."""

from enum import StrEnum

JWT_ACCESS_TOKEN_MINUTES = 60


class Role(StrEnum):
    LEARNER = "learner"
    ADMIN = "admin"


LOGIN_MAX_FAILURES = 5
"""Failed sign-ins allowed per username and client within the window before further attempts are refused."""
LOGIN_FAILURE_WINDOW_SECONDS = 300.0
USERNAME_MIN_CHARS = 3
USERNAME_MAX_CHARS = 64
USERNAME_EXTRA_CHARACTERS = "_.-"
"""Allowed in usernames besides ASCII letters and digits."""
PASSWORD_MIN_CHARS = 8
PASSWORD_MAX_CHARS = 128
DISPLAY_NAME_MAX_CHARS = 80
