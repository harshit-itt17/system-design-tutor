"""Password hashing with bcrypt."""

import bcrypt

from app.constants.auth import PASSWORD_MAX_BYTES as _MAX_PASSWORD_BYTES


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:_MAX_PASSWORD_BYTES], bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode()[:_MAX_PASSWORD_BYTES], password_hash.encode())
