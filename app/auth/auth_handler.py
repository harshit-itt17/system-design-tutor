"""JWT access tokens (HS256)."""

from datetime import UTC, datetime, timedelta

import jwt

from app.config.settings import Settings
from app.constants.auth import JWT_ACCESS_TOKEN_MINUTES
from app.core.exceptions import TutorError

_ALGORITHM = "HS256"


class AuthenticationError(TutorError):
    """Missing, expired or invalid credentials."""


def create_access_token(settings: Settings, student_id: int, role: str) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(student_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(claims, settings.jwt_secret_key.get_secret_value(), algorithm=_ALGORITHM)


def decode_access_token(settings: Settings, token: str) -> tuple[int, str]:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        return int(claims["sub"]), str(claims.get("role", ""))
    except (jwt.PyJWTError, ValueError) as error:
        raise AuthenticationError("Invalid or expired token") from error
