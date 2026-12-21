"""Open-ended chat: conversations persist, each reply sees the earlier turns, ownership is enforced."""

import pytest

from app.agents.chat_agent import ChatAgent
from app.constants.chat import NEW_CONVERSATION_TITLE
from app.core.container import Container
from app.core.exceptions import NotFoundError
from app.model_factory.llm.base import ChatMessage, LlmUnavailableError
from app.services.chat_service import ChatService
from tests.fakes import ScriptedLlm

pytestmark = pytest.mark.integration


def _chat_service(container: Container, llm: ScriptedLlm) -> ChatService:
    return ChatService(container.database, container.learners, ChatAgent(llm, container.content))


def _numbered_reply(messages: list[ChatMessage]) -> str:
    return f"Reply number {sum(1 for m in messages if m['role'] == 'assistant') + 1} [1]"


def test_send_message_second_reply_sees_first_exchange_in_history(container: Container) -> None:
    llm = ScriptedLlm(_numbered_reply)
    chat = _chat_service(container, llm)
    student = container.learners.create_student("Chatty")
    conversation = chat.start_conversation(student.id)

    chat.send_message(conversation.id, student.id, "What is latency?")
    view = chat.send_message(conversation.id, student.id, "And why does it matter?")

    second_call = llm.calls[1]
    assert {"role": "user", "content": "What is latency?"} in second_call
    assert {"role": "assistant", "content": "Reply number 1 [1]"} in second_call
    assert [m.role for m in view.messages] == ["learner", "tutor", "learner", "tutor"]
    assert view.messages[-1].content == "Reply number 2 [1]"
    assert view.messages[-1].citations


def test_send_message_first_message_becomes_title(container: Container) -> None:
    chat = _chat_service(container, ScriptedLlm(_numbered_reply))
    student = container.learners.create_student("Titled")
    conversation = chat.start_conversation(student.id)
    assert conversation.title == NEW_CONVERSATION_TITLE

    view = chat.send_message(conversation.id, student.id, "How does caching reduce load?")

    assert view.title == "How does caching reduce load?"
    assert [c.title for c in chat.list_conversations(student.id)] == [view.title]


def test_send_message_llm_down_falls_back_to_cited_source(container: Container) -> None:
    def unavailable(_: list[ChatMessage]) -> str:
        raise LlmUnavailableError("down")

    chat = _chat_service(container, ScriptedLlm(unavailable))
    student = container.learners.create_student("Offline")
    conversation = chat.start_conversation(student.id)

    view = chat.send_message(conversation.id, student.id, "What is a load balancer?")

    assert "[1]" in view.messages[-1].content
    assert view.messages[-1].citations


def test_get_conversation_of_another_learner_raises_not_found(container: Container) -> None:
    chat = _chat_service(container, ScriptedLlm(_numbered_reply))
    owner = container.learners.create_student("Owner")
    intruder = container.learners.create_student("Intruder")
    conversation = chat.start_conversation(owner.id)

    with pytest.raises(NotFoundError):
        chat.get_conversation(conversation.id, intruder.id)
    with pytest.raises(NotFoundError):
        chat.send_message(conversation.id, intruder.id, "Let me in")


def test_start_conversation_unknown_learner_raises_not_found(container: Container) -> None:
    chat = _chat_service(container, ScriptedLlm(_numbered_reply))
    with pytest.raises(NotFoundError):
        chat.start_conversation(987654)


def test_start_stream_pieces_join_into_the_stored_reply(container: Container) -> None:
    chat = _chat_service(container, ScriptedLlm(lambda _: "Leaders replicate writes to followers [1]."))
    student = container.learners.create_student("Streamer")
    conversation = chat.start_conversation(student.id)

    events = list(chat.start_stream(conversation.id, student.id, "How does replication work?"))

    tokens = [event.text for event in events if event.event == "token"]
    done = events[-1]
    assert len(tokens) > 1
    assert done.event == "done" and done.conversation is not None
    assert done.conversation.messages[-1].content == "".join(tokens) == "Leaders replicate writes to followers [1]."


def test_start_stream_other_learners_conversation_fails_before_streaming(container: Container) -> None:
    chat = _chat_service(container, ScriptedLlm(lambda _: "never sent"))
    owner = container.learners.create_student("StreamOwner")
    intruder = container.learners.create_student("StreamIntruder")
    conversation = chat.start_conversation(owner.id)

    with pytest.raises(NotFoundError):
        chat.start_stream(conversation.id, intruder.id, "Let me in")  # raised on the call, not mid-stream
