from pydantic import BaseModel, Field, SecretStr, field_validator

from app.constants.auth import DISPLAY_NAME_MAX_CHARS, PASSWORD_MAX_BYTES, PASSWORD_MIN_CHARS, USERNAME_MAX_CHARS
from app.constants.tutoring import TeachingStyle
from app.models.schemas.common_schema import Username


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=DISPLAY_NAME_MAX_CHARS)
    username: Username
    password: SecretStr = Field(min_length=PASSWORD_MIN_CHARS)
    teaching_style: TeachingStyle = TeachingStyle.EXAMPLE_FIRST

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, password: SecretStr) -> SecretStr:
        if len(password.get_secret_value().encode()) > PASSWORD_MAX_BYTES:
            raise ValueError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes")
        return password


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=USERNAME_MAX_CHARS)
    password: SecretStr = Field(min_length=1, max_length=PASSWORD_MAX_BYTES)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret
