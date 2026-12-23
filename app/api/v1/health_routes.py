from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import ContainerDep

router = APIRouter(tags=["health"])


@router.get("/health")
def health(container: ContainerDep) -> dict[str, str]:
    with container.database.session() as session:
        session.execute(text("SELECT 1"))
    return {"status": "ok"}
