from ui.views.admin_curriculum import concept_label, edge_label
from ui.views.library import book_label

UNSAFE = '<img src=x onerror="alert(1)">'


def test_book_title_escaped() -> None:
    label = book_label({"title": UNSAFE, "status": "ready"})

    assert "<img" not in label
    assert "&lt;img" in label


def test_concept_name_escaped() -> None:
    assert "<img" not in concept_label({"name": UNSAFE, "level": 1})


def test_edge_names_escaped() -> None:
    label = edge_label({"prerequisite_key": "a", "concept_key": "b"}, {"a": UNSAFE, "b": UNSAFE})

    assert "<img" not in label
    assert label.count("&lt;img") == 2
