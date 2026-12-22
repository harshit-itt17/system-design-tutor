import pytest
from pydantic import ValidationError

from app.constants.curriculum import Difficulty
from app.models.schemas.tutor_schema import QuestionDraft, QuestionOption


def _draft(**changes: object) -> dict[str, object]:
    draft: dict[str, object] = {
        "stem": "What happens on a cache miss in cache-aside?",
        "options": [
            {"text": "The app loads from the database and fills the cache"},
            {"text": "The cache loads from the database itself", "misconception": "Thinks the cache reads storage"},
            {"text": "The request fails", "misconception": "Thinks a miss is an error"},
            {"text": "The cache returns stale data", "misconception": "Confuses a miss with staleness"},
        ],
        "correct_index": 0,
        "explanation": "In cache-aside the application owns loading.",
        "difficulty": "easy",
        "evidence_chunk_id": 7,
    }
    draft.update(changes)
    return draft


def test_valid_draft_accepted() -> None:
    draft = QuestionDraft.model_validate(_draft())
    assert draft.difficulty == Difficulty.EASY
    assert isinstance(draft.options[1], QuestionOption)


def test_misconception_required() -> None:
    options = _draft()["options"]
    assert isinstance(options, list)
    options[2] = {"text": "The request fails"}
    with pytest.raises(ValidationError, match="misconception"):
        QuestionDraft.model_validate(_draft(options=options))


def test_unknown_difficulty_rejected() -> None:
    with pytest.raises(ValidationError):
        QuestionDraft.model_validate(_draft(difficulty="trivial"))


def test_repeated_options_rejected() -> None:
    options = _draft()["options"]
    assert isinstance(options, list)
    options[3] = {"text": "The request fails", "misconception": "Duplicate"}
    with pytest.raises(ValidationError, match="distinct"):
        QuestionDraft.model_validate(_draft(options=options))
