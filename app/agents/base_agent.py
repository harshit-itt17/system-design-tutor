"""Every agent is a LangGraph node: it reads the state and returns a partial update."""

from abc import ABC, abstractmethod
from typing import Any

from app.constants.tutoring import MessageKind
from app.models.state.tutor_state import TutorState


class BaseAgent(ABC):
    name: str = "agent"

    @abstractmethod
    def run(self, state: TutorState) -> dict[str, Any]: ...

    def __call__(self, state: TutorState) -> dict[str, Any]:
        return self.run(state)


def tutor_message(kind: MessageKind, content: str, **details: Any) -> dict[str, Any]:
    """A transcript entry written by the tutor."""
    return {"role": "tutor", "kind": kind.value, "content": content, "details": details}
