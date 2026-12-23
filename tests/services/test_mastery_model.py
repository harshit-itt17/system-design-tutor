import pytest

from app.services.mastery_model import MasteryModel


def test_correct_raises_mastery() -> None:
    model = MasteryModel()
    assert model.update(model.prior, is_correct=True) > model.prior


def test_wrong_lowers_mastery() -> None:
    assert MasteryModel().update(0.9, is_correct=False) < 0.9


def test_three_correct_masters() -> None:
    model = MasteryModel()
    probability = model.prior
    for _ in range(3):
        probability = model.update(probability, is_correct=True)
    assert probability >= 0.8


@pytest.mark.parametrize("probability", [0.0, 0.2, 0.5, 0.99])
@pytest.mark.parametrize("is_correct", [True, False])
def test_mastery_stays_in_range(probability: float, is_correct: bool) -> None:
    assert 0.0 <= MasteryModel().update(probability, is_correct) <= 1.0
