from ui.api_client import _server_sent_events


def test_sse_events_parsed_as_json() -> None:
    lines = [
        "event: token",
        'data: {"text": "Hello"}',
        "",
        "event: token",
        'data: {"text": " world"}',
        "",
        "event: done",
        'data: {"conversation": {"id": 3}}',
        "",
    ]

    events = list(_server_sent_events(iter(lines)))

    assert events == [
        ("token", {"text": "Hello"}),
        ("token", {"text": " world"}),
        ("done", {"conversation": {"id": 3}}),
    ]
