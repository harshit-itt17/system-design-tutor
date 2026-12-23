"""Registration and login."""

from pydantic import SecretStr

from app.auth.auth_handler import AuthenticationError, create_access_token
from app.auth.login_throttle import LoginThrottle
from app.config.settings import Settings
from app.constants.auth import Role
from app.constants.tutoring import TeachingStyle
from app.models.db import Student
from app.services.learner_service import LearnerService
from app.utils.logger import get_logger
from app.utils.security import verify_password

logger = get_logger(__name__)


class AuthService:
    def __init__(self, settings: Settings, learners: LearnerService, throttle: LoginThrottle) -> None:
        self._settings = settings
        self._learners = learners
        self._throttle = throttle

    def register(self, name: str, username: str, password: SecretStr, teaching_style: TeachingStyle) -> Student:
        return self._learners.create_student(
            name=name, username=username, password=password.get_secret_value(), teaching_style=teaching_style
        )

    def login(self, username: str, password: SecretStr) -> str:
        if self._throttle.is_locked(username):
            raise AuthenticationError("Too many failed attempts. Try again in a few minutes.")
        student = self._learners.find_by_username(username)
        if (
            student is None
            or not student.password_hash
            or not verify_password(password.get_secret_value(), student.password_hash)
        ):
            self._throttle.record_failure(username)
            logger.warning("Failed login attempt")  # no username: it is personal data
            raise AuthenticationError("Incorrect username or password")
        self._throttle.reset(username)
        return create_access_token(self._settings, student.id, student.role)

    def ensure_bootstrap_admin(self) -> None:
        """Create the configured admin account once, so a fresh install can be administered."""
        password = self._settings.bootstrap_admin_password
        username = self._settings.bootstrap_admin_username
        if password is None or self._learners.find_by_username(username) is not None:
            return
        self._learners.create_student(
            name="Administrator", username=username, password=password.get_secret_value(), role=Role.ADMIN
        )
        logger.info("Created bootstrap admin account %r", username)
