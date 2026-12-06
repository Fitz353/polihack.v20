"""What agent 2, the client assistant, reads and sends for its client (/api/assistant)."""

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
