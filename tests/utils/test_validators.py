from app.utils.validators import is_valid_username


def test_username_characters() -> None:
    assert is_valid_username("bea.k-2_x")
    assert not is_valid_username("bea k")
    assert not is_valid_username("be")
