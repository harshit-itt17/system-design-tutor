"""Concepts and the prerequisite graph. The graph is walked with recursive CTEs."""

from collections.abc import Sequence

from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session, aliased
from sqlalchemy.sql.expression import CTE

from app.constants.curriculum import CurriculumStatus
from app.models.db import Concept, ConceptPrerequisite

_MAX_DEPTH = 20


class ConceptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, concept_id: int) -> Concept | None:
        return self._session.get(Concept, concept_id)

    def get_by_key(self, key: str) -> Concept | None:
        return self._session.scalar(select(Concept).where(Concept.key == key))

    def list_concepts(self, status: CurriculumStatus | None = CurriculumStatus.ACTIVE) -> Sequence[Concept]:
        query = select(Concept).order_by(Concept.level, Concept.name)
        if status is not None:
            query = query.where(Concept.status == status)
        return self._session.scalars(query).all()

    def add(self, concept: Concept) -> Concept:
        self._session.add(concept)
        self._session.flush()
        return concept

    def list_edges(self, status: CurriculumStatus | None = CurriculumStatus.ACTIVE) -> Sequence[ConceptPrerequisite]:
        query = select(ConceptPrerequisite).order_by(ConceptPrerequisite.id)
        if status is not None:
            query = query.where(ConceptPrerequisite.status == status)
        return self._session.scalars(query).all()

    def get_edge(self, edge_id: int) -> ConceptPrerequisite | None:
        return self._session.get(ConceptPrerequisite, edge_id)

    def find_edge(self, concept_id: int, prerequisite_id: int) -> ConceptPrerequisite | None:
        return self._session.scalar(
            select(ConceptPrerequisite).where(
                ConceptPrerequisite.concept_id == concept_id,
                ConceptPrerequisite.prerequisite_id == prerequisite_id,
            )
        )

    def add_edge(self, edge: ConceptPrerequisite) -> ConceptPrerequisite:
        self._session.add(edge)
        self._session.flush()
        return edge

    def direct_prerequisites(self, concept_id: int) -> Sequence[Concept]:
        query = (
            select(Concept)
            .join(ConceptPrerequisite, ConceptPrerequisite.prerequisite_id == Concept.id)
            .where(
                ConceptPrerequisite.concept_id == concept_id,
                ConceptPrerequisite.status == CurriculumStatus.ACTIVE,
                Concept.status == CurriculumStatus.ACTIVE,
            )
            .order_by(Concept.level, Concept.name)
        )
        return self._session.scalars(query).all()

    def ancestors(self, concept_id: int) -> list[tuple[Concept, int]]:
        """Every concept `concept_id` depends on, transitively, with its distance (1 = direct)."""
        walk = _ancestor_walk(concept_id)
        depth = func.min(walk.c.depth)
        rows = self._session.execute(
            select(Concept, depth)
            .join(walk, walk.c.concept_id == Concept.id)
            .where(Concept.status == CurriculumStatus.ACTIVE)
            .group_by(Concept.id)
            .order_by(depth, Concept.name)
        ).all()
        return [(row[0], int(row[1])) for row in rows]

    def would_create_cycle(self, concept_id: int, prerequisite_id: int) -> bool:
        """Adding "concept requires prerequisite" loops if the prerequisite already requires the concept."""
        if concept_id == prerequisite_id:
            return True
        walk = _ancestor_walk(prerequisite_id)
        count = self._session.scalar(select(func.count()).select_from(walk).where(walk.c.concept_id == concept_id))
        return bool(count)


def _ancestor_walk(start_id: int) -> CTE:
    """Recursive CTE over active edges: (concept_id, depth) for every prerequisite of `start_id`."""
    first = aliased(ConceptPrerequisite)
    walk = (
        select(first.prerequisite_id.label("concept_id"), literal(1).label("depth"))
        .where(first.concept_id == start_id, first.status == CurriculumStatus.ACTIVE)
        .cte("ancestor_walk", recursive=True)
    )
    step = aliased(ConceptPrerequisite)
    return walk.union(
        select(step.prerequisite_id, walk.c.depth + 1)
        .join(walk, step.concept_id == walk.c.concept_id)
        .where(step.status == CurriculumStatus.ACTIVE, walk.c.depth < _MAX_DEPTH)
    )
