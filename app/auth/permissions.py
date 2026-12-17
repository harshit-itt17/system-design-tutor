"""Who may see what: learners see only their own record; admins see everything."""

from dataclasses import dataclass

from app.constants.auth import Role
from app.core.exceptions import TutorError


class PermissionDeniedError(TutorError):
    """The caller may not access this resource."""


@dataclass(frozen=True)
class CurrentUser:
    student_id: int
    role: Role

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN


def ensure_can_access_learner(user: CurrentUser, student_id: int) -> None:
    if not user.is_admin and user.student_id != student_id:
        raise PermissionDeniedError("You can only access your own learning record")


def ensure_admin(user: CurrentUser) -> None:
    if not user.is_admin:
        raise PermissionDeniedError("Admin access required")
