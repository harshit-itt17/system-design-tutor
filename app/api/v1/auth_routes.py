from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import ContainerDep, CurrentUserDep, get_auth_service
from app.models.schemas.auth_schema import LoginRequest, RegisterRequest, TokenResponse
from app.models.schemas.learner_schema import LearnerResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, auth: AuthServiceDep) -> LearnerResponse:
    student = auth.register(request.name, request.username, request.password, request.teaching_style)
    return LearnerResponse.model_validate(student)


@router.post("/login")
def login(request: LoginRequest, auth: AuthServiceDep) -> TokenResponse:
    return TokenResponse(access_token=auth.login(request.username, request.password))


@router.get("/me")
def me(user: CurrentUserDep, container: ContainerDep) -> LearnerResponse:
    return LearnerResponse.model_validate(container.learners.get_student(user.student_id))
