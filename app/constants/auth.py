"""Roles and token lifetime."""

from enum import StrEnum

JWT_ACCESS_TOKEN_MINUTES = 60


class Role(StrEnum):
    LEARNER = "learner"
    ADMIN = "admin"


LOGIN_MAX_FAILURES = 5
"""Failed sign-ins allowed per username within the window before further attempts are refused.
Counted in memory by each API process, so with several processes each keeps its own count."""
LOGIN_FAILURE_WINDOW_SECONDS = 300.0
USERNAME_MIN_CHARS = 3
USERNAME_MAX_CHARS = 64
USERNAME_EXTRA_CHARACTERS = "_.-"
"""Allowed in usernames besides ASCII letters and digits."""
PASSWORD_MIN_CHARS = 8
PASSWORD_MAX_BYTES = 72
"""bcrypt ignores everything after 72 bytes (UTF-8), so a longer password is refused instead of silently cut."""
DISPLAY_NAME_MAX_CHARS = 80
