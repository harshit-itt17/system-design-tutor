"""Loads the seed curriculum. Idempotent: existing concepts, edges and questions are left alone."""

from pathlib import Path
from typing import Any

import yaml

from app.constants.curriculum import CurriculumStatus, Difficulty, Origin, QuestionStatus
from app.core.database import Database
from app.models.db import Concept, ConceptPrerequisite, Question
from app.models.schemas.tutor_schema import QuestionOption
from app.repositories.concept_repository import ConceptRepository
from app.repositories.question_repository import QuestionRepository

SEED_FILE = Path(__file__).resolve().parent.parent / "seed" / "curriculum.yaml"


def seed_curriculum(database: Database, seed_file: Path = SEED_FILE) -> dict[str, int]:
    seed: dict[str, Any] = yaml.safe_load(seed_file.read_text(encoding="utf-8"))
    added = {"concepts": 0, "edges": 0, "questions": 0}
    with database.session() as session:
        concepts = ConceptRepository(session)
        for item in seed["concepts"]:
            if concepts.get_by_key(item["key"]) is None:
                concepts.add(Concept(**item, origin=Origin.SEED, status=CurriculumStatus.ACTIVE))
                added["concepts"] += 1
        ids = {concept.key: concept.id for concept in concepts.list_concepts(status=None)}

        for concept_key, prerequisite_key in seed["edges"]:
            concept_id, prerequisite_id = ids[concept_key], ids[prerequisite_key]
            if concepts.find_edge(concept_id, prerequisite_id) is None:
                concepts.add_edge(ConceptPrerequisite(concept_id=concept_id, prerequisite_id=prerequisite_id))
                added["edges"] += 1

        questions = QuestionRepository(session)
        existing_stems = {question.stem for question in questions.list_questions(status=None)}
        for item in seed["questions"]:
            if item["stem"] in existing_stems:
                continue
            options = [QuestionOption.model_validate(option).model_dump() for option in item["options"]]
            questions.add(
                Question(
                    concept_id=ids[item["concept"]],
                    stem=item["stem"],
                    options=options,
                    correct_index=item["answer"],
                    explanation=item["explanation"],
                    difficulty=Difficulty(item["difficulty"]),
                    origin=Origin.SEED,
                    status=QuestionStatus.APPROVED,
                    citation=item.get("citation"),
                )
            )
            added["questions"] += 1
    return added
