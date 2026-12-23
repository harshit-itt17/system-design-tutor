from fastapi import APIRouter

from app.api.deps import ContainerDep, CurrentUserDep
from app.constants.curriculum import CurriculumStatus
from app.models.schemas.admin_schema import CurriculumGraph
from app.models.schemas.tutor_schema import ConceptView

router = APIRouter(prefix="/concepts", tags=["concepts"])


@router.get("")
def list_concepts(container: ContainerDep, _: CurrentUserDep) -> list[ConceptView]:
    """Active topics, by level then name."""
    return container.curriculum.list_concepts(CurriculumStatus.ACTIVE)


@router.get("/graph")
def concept_graph(container: ContainerDep, _: CurrentUserDep) -> CurriculumGraph:
    """The live prerequisite graph: active concepts and active edges."""
    return CurriculumGraph(
        concepts=container.curriculum.list_concept_records(CurriculumStatus.ACTIVE),
        edges=container.curriculum.list_edges(CurriculumStatus.ACTIVE),
    )
