from ui.components.session_state import sign_out


def test_sign_out_clears_user_state() -> None:
    state = {
        "token": "t",
        "learner": {"id": 1},
        "active_sessions": {1: "s"},
        "active_conversations": {1: 7},
        "_client": object(),
        "_client_token": "t",
        "chat-panel-open": True,
    }

    sign_out(state)

    assert state == {"chat-panel-open": True}
