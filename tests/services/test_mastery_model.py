import pytest

from app.services.mastery_model import MasteryModel


def test_update_correct_answer_raises_mastery() -> None:
    model = MasteryModel()
    assert model.update(model.prior, is_correct=True) > model.prior


def test_update_wrong_answer_from_high_mastery_lowers_it() -> None:
    assert MasteryModel().update(0.9, is_correct=False) < 0.9


def test_update_three_correct_answers_reaches_mastery_threshold() -> None:
    model = MasteryModel()
    probability = model.prior
    for _ in range(3):
        probability = model.update(probability, is_correct=True)
    assert probability >= 0.8


@pytest.mark.parametrize("probability", [0.0, 0.2, 0.5, 0.99])
@pytest.mark.parametrize("is_correct", [True, False])
def test_update_any_input_stays_a_probability(probability: float, is_correct: bool) -> None:
    assert 0.0 <= MasteryModel().update(probability, is_correct) <= 1.0
