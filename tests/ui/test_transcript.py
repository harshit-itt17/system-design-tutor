from typing import Any

import pytest

from ui.components import transcript


@pytest.fixture
def rendered(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    output: list[str] = []
    monkeypatch.setattr(transcript.st, "markdown", lambda text, **_: output.append(text))
    return output


def _citation(url: str) -> dict[str, Any]:
    return {"number": 1, "citation": "DDIA, p. 10", "url": url}


def test_web_citation_linked(rendered: list[str]) -> None:
    transcript.render_citations([_citation("https://example.com/book")])

    assert 'href="https://example.com/book"' in rendered[0]


def test_script_url_not_linked(rendered: list[str]) -> None:
    transcript.render_citations([_citation("javascript:alert(1)")])

    assert "href" not in rendered[0]
