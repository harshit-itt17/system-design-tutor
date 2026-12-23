"""FastAPI dependencies: the container and the current user."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.auth_handler import AuthenticationError, decode_access_token
from app.auth.permissions import CurrentUser, ensure_admin, ensure_can_access_learner
from app.constants.auth import Role
from app.core.container import Container
from app.services.auth_service import AuthService

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


def get_auth_service(request: Request) -> AuthService:
    auth_service: AuthService = request.app.state.auth_service
    return auth_service


ContainerDep = Annotated[Container, Depends(get_container)]


def get_current_user(
    container: ContainerDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    if credentials is None:
        raise AuthenticationError("Sign in required")
    student_id, _ = decode_access_token(container.settings, credentials.credentials)
    student = container.learners.get_student(student_id)  # role is re-read: a demoted admin loses access
    return CurrentUser(student_id=student.id, role=Role(student.role))


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def learner_access(student_id: int, user: CurrentUserDep) -> int:
    """Path dependency: the learner id, once the caller is allowed to see that learner."""
    ensure_can_access_learner(user, student_id)
    return student_id


def admin_user(user: CurrentUserDep) -> CurrentUser:
    ensure_admin(user)
    return user


LearnerIdDep = Annotated[int, Depends(learner_access)]


AdminDep = Annotated[CurrentUser, Depends(admin_user)]
