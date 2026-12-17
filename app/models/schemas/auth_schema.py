from pydantic import BaseModel, Field, SecretStr

from app.constants.auth import DISPLAY_NAME_MAX_CHARS, PASSWORD_MAX_CHARS, PASSWORD_MIN_CHARS, USERNAME_MAX_CHARS
from app.constants.tutoring import TeachingStyle
from app.models.schemas.common_schema import Username


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=DISPLAY_NAME_MAX_CHARS)
    username: Username
    password: SecretStr = Field(min_length=PASSWORD_MIN_CHARS, max_length=PASSWORD_MAX_CHARS)
    teaching_style: TeachingStyle = TeachingStyle.EXAMPLE_FIRST


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=USERNAME_MAX_CHARS)
    password: SecretStr = Field(min_length=1, max_length=PASSWORD_MAX_CHARS)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
