"""What agent 2, the client assistant, reads and sends for its client (/api/assistant)."""

from typing import Any, Literal

from pydantic import Field

from app.schemas import Schema
from app.schemas.document import ChecklistItem, DocRequestAnswer


class CaseChecklist(Schema):
    """One of the client's cases and the documents their side still brings."""

    case_id: int
    case_number: str
    items: list[ChecklistItem]


class AssistantAnswer(DocRequestAnswer):
    # True only after the client confirmed this very answer in agent 2 (its require_confirmation tool call).
    approved: bool = False


# The client's chat with their assistant (/api/my-assistant), relayed over A2A (app/agent/client_chat.py).


class ChatTool(Schema):
    name: str
    # waiting: paused for the client's OK; rejected: the client said no, so it never ran.
    status: Literal["running", "done", "error", "waiting", "rejected"]
    error: str | None = None


class ChatMessage(Schema):
    id: str
    # office: a request the office's agent sent to this client's assistant (over A2A).
    role: Literal["client", "assistant", "office"]
    text: str | None = None
    tool: ChatTool | None = None
    a2ui: list[dict[str, Any]] | None = None  # what the tool showed, as A2UI messages


class PendingConfirmation(Schema):
    """A tool call the assistant paused on until the client says yes or no (answering a request)."""

    task_id: str
    call_id: str
    tool: str
    args: dict[str, Any]


class Conversation(Schema):
    messages: list[ChatMessage]
    pending: PendingConfirmation | None = None


class ChatText(Schema):
    text: str = Field(min_length=1, max_length=4000)


class ChatDecision(Schema):
    task_id: str
    call_id: str
    confirmed: bool
