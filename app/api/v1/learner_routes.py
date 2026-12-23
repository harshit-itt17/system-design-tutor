from fastapi import APIRouter

from app.api.deps import AdminDep, ContainerDep, LearnerIdDep
from app.models.schemas.learner_schema import LearnerResponse, UpdateLearnerRequest
from app.models.schemas.tutor_schema import MasteryView

router = APIRouter(prefix="/learners", tags=["learners"])


@router.get("")
def list_learners(container: ContainerDep, _: AdminDep) -> list[LearnerResponse]:
    return [LearnerResponse.model_validate(s) for s in container.learners.list_students()]


@router.get("/{student_id}")
def get_learner(student_id: LearnerIdDep, container: ContainerDep) -> LearnerResponse:
    return LearnerResponse.model_validate(container.learners.get_student(student_id))


@router.patch("/{student_id}")
def update_learner(student_id: LearnerIdDep, request: UpdateLearnerRequest, container: ContainerDep) -> LearnerResponse:
    return LearnerResponse.model_validate(container.learners.update_teaching_style(student_id, request.teaching_style))


@router.get("/{student_id}/mastery")
def get_mastery(student_id: LearnerIdDep, container: ContainerDep) -> list[MasteryView]:
    return container.learners.get_mastery(student_id)
