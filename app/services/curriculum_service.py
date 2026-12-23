"""The concept graph (tool: get_prerequisites) and admin review of concept and edge statuses."""

from app.constants.curriculum import CurriculumStatus
from app.core.database import Database
from app.core.exceptions import NotFoundError, ValidationError
from app.models.db import Concept
from app.models.schemas.tutor_schema import ConceptRecord, ConceptView, GraphEdge
from app.repositories.concept_repository import ConceptRepository


class CurriculumService:
    def __init__(self, database: Database) -> None:
        self._database = database

    # --- reads ---

    def list_concepts(self, status: CurriculumStatus | None = CurriculumStatus.ACTIVE) -> list[ConceptView]:
        with self._database.session() as session:
            return [_view(concept) for concept in ConceptRepository(session).list_concepts(status)]

    def list_concept_records(self, status: CurriculumStatus | None = None) -> list[ConceptRecord]:
        """Concepts with their provenance, for the admin review page."""
        with self._database.session() as session:
            return [
                ConceptRecord(
                    **_view(c).model_dump(),
                    origin=c.origin,
                    status=c.status,
                    citation=c.citation,
                    review_note=c.review_note,
                )
                for c in ConceptRepository(session).list_concepts(status)
            ]

    def coverage_keywords(self) -> dict[str, list[str]]:
        """Active topic name -> the terms a book must mention for that topic to count as covered."""
        with self._database.session() as session:
            return {c.name: list(c.keywords) for c in ConceptRepository(session).list_concepts() if c.keywords}

    def get_concept(self, concept_id: int) -> ConceptView:
        with self._database.session() as session:
            concept = ConceptRepository(session).get(concept_id)
        if concept is None:
            raise NotFoundError("Concept not found")
        return _view(concept)

    def get_concept_by_key(self, key: str) -> ConceptView | None:
        with self._database.session() as session:
            concept = ConceptRepository(session).get_by_key(key)
        return _view(concept) if concept else None

    def get_prerequisites(self, concept_id: int) -> list[ConceptView]:
        with self._database.session() as session:
            return [_view(concept) for concept in ConceptRepository(session).direct_prerequisites(concept_id)]

    def get_ancestors(self, concept_id: int) -> list[tuple[ConceptView, int]]:
        with self._database.session() as session:
            return [(_view(concept), depth) for concept, depth in ConceptRepository(session).ancestors(concept_id)]

    def list_edges(self, status: CurriculumStatus | None = CurriculumStatus.ACTIVE) -> list[GraphEdge]:
        with self._database.session() as session:
            repository = ConceptRepository(session)
            keys = {concept.id: concept.key for concept in repository.list_concepts(status=None)}
            return [
                GraphEdge(
                    id=edge.id,
                    concept_key=keys[edge.concept_id],
                    prerequisite_key=keys[edge.prerequisite_id],
                    origin=edge.origin,
                    status=edge.status,
                    rationale=edge.rationale,
                    citation=edge.citation,
                    review_note=edge.review_note,
                )
                for edge in repository.list_edges(status)
            ]

    # --- admin review ---

    def set_edge_status(self, edge_id: int, status: CurriculumStatus) -> None:
        with self._database.session() as session:
            repository = ConceptRepository(session)
            edge = repository.get_edge(edge_id)
            if edge is None:
                raise NotFoundError("Edge not found")
            if status == CurriculumStatus.ACTIVE and repository.would_create_cycle(
                edge.concept_id, edge.prerequisite_id
            ):
                raise ValidationError("Activating this edge would create a cycle")
            edge.status = status

    def set_concept_status(self, concept_id: int, status: CurriculumStatus) -> None:
        with self._database.session() as session:
            concept = ConceptRepository(session).get(concept_id)
            if concept is None:
                raise NotFoundError("Concept not found")
            concept.status = status


def _view(concept: Concept) -> ConceptView:
    return ConceptView(
        id=concept.id,
        key=concept.key,
        name=concept.name,
        description=concept.description,
        level=concept.level,
        keywords=list(concept.keywords),
    )
