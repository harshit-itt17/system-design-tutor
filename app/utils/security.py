"""Password hashing with bcrypt."""

import bcrypt

_MAX_PASSWORD_BYTES = 72  # bcrypt ignores anything longer


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:_MAX_PASSWORD_BYTES], bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode()[:_MAX_PASSWORD_BYTES], password_hash.encode())
