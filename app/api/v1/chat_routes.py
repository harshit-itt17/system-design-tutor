from fastapi import APIRouter, status
from fastapi.responses import StreamingResponse

from app.api.deps import ContainerDep, LearnerIdDep
from app.models.schemas.chat_schema import ChatStreamEvent, ConversationSummary, ConversationView
from app.models.schemas.session_schema import ChatRequest

router = APIRouter(prefix="/learners/{student_id}/conversations", tags=["chat"])


@router.get("")
def list_conversations(student_id: LearnerIdDep, container: ContainerDep) -> list[ConversationSummary]:
    return container.chat.list_conversations(student_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def start_conversation(student_id: LearnerIdDep, container: ContainerDep) -> ConversationView:
    return container.chat.start_conversation(student_id)


@router.get("/{conversation_id}")
def get_conversation(student_id: LearnerIdDep, conversation_id: int, container: ContainerDep) -> ConversationView:
    return container.chat.get_conversation(conversation_id, student_id)


@router.post("/{conversation_id}/messages")
def send_message(
    student_id: LearnerIdDep, conversation_id: int, request: ChatRequest, container: ContainerDep
) -> ConversationView:
    return container.chat.send_message(conversation_id, student_id, request.text)


@router.post("/{conversation_id}/messages/stream")
def stream_message(
    student_id: LearnerIdDep, conversation_id: int, request: ChatRequest, container: ContainerDep
) -> StreamingResponse:
    """The reply as server-sent events: `token` events with text pieces, then one `done` event with the stored
    conversation (citations included). Access errors are ordinary HTTP errors returned before the stream."""
    events = container.chat.start_stream(conversation_id, student_id, request.text)
    return StreamingResponse(
        (_server_sent_event(event) for event in events),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _server_sent_event(event: ChatStreamEvent) -> str:
    """One SSE frame: the event name, then its JSON payload, then a blank line."""
    return f"event: {event.event}\ndata: {event.model_dump_json(exclude={'event'})}\n\n"
