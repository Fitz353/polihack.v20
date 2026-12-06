"""Documents, the checklist, extracted and confirmed fields, checks, requests, legal questions and drafts."""

from datetime import datetime
from typing import Any, Literal

from app.models.enums import (
    Actor,
    Approval,
    CheckKey,
    CheckStatus,
    DocParty,
    DocType,
    DraftStatus,
    FieldStatus,
    LegalQuestionKind,
    LegalQuestionStatus,
    Phase,
    RequestKind,
    RequestStatus,
    ValidityKind,
)
from app.schemas import Schema


class Document(Schema):
    id: int
    case_id: int
    doc_type: DocType
    party: DocParty
    version: int
    is_current: bool
    filename: str
    mime_type: str
    size_bytes: int
    uploaded_by_id: int
    created_at: datetime


class ChecklistItem(Schema):
    """A checklist row that applies to this case, and where it stands."""

    doc_type: DocType
    from_party: DocParty
    phase: Phase
    validity_kind: ValidityKind
    validity_amount: int | None
    status: Literal["missing", "uploaded", "expired"]
    document_id: int | None


class ExtractedField(Schema):
    id: int
    document_id: int
    field_key: str
    value: str
    page: int | None
    quote: str | None


class CaseField(Schema):
    id: int
    field_key: str
    value: str
    status: FieldStatus
    # Clean: the same value in two documents and no conflict; confirmed together in one click.
    clean: bool
    sources: list[ExtractedField]
    confirmed_by_id: int | None
    confirmed_at: datetime | None


class Confirmed(Schema):
    confirmed: int


class FieldConfirm(Schema):
    # One of the values the field's documents were read with; empty confirms the current value.
    value: str | None = None


class CheckResult(Schema):
    check_key: CheckKey
    status: CheckStatus
    details: dict[str, Any]
    document_ids: list[int]
    updated_at: datetime


class DocRequestCreate(Schema):
    to_user_id: int
    kind: RequestKind
    doc_type: DocType | None = None
    message: str
    due_at: datetime | None = None


class DocRequest(DocRequestCreate):
    id: int
    case_id: int
    created_by_actor: Actor
    status: RequestStatus
    answer_text: str | None
    answer_document_id: int | None
    answered_at: datetime | None
    created_at: datetime


class DocRequestAnswer(Schema):
    answer_text: str | None = None
    answer_document_id: int | None = None


class LegalQuestion(Schema):
    id: int
    case_id: int
    kind: LegalQuestionKind
    question: str
    status: LegalQuestionStatus
    decision: str | None
    decided_by_id: int | None
    decided_at: datetime | None


class LegalDecision(Schema):
    decision: str


class Draft(Schema):
    id: int
    case_id: int
    version: int
    status: DraftStatus
    comment: str | None
    approved_by_id: int | None
    approved_at: datetime | None
    created_at: datetime


class DraftSendBack(Schema):
    comment: str


class AgentAction(Schema):
    id: int
    actor: Actor
    on_behalf_of_user_id: int | None
    case_id: int | None
    thread_id: str | None
    tool: str
    args: dict[str, Any]
    approval: Approval
    result: dict[str, Any] | None
    error: str | None
    created_at: datetime


class PendingApproval(Schema):
    """A paused tool call waiting for the user, reloaded after a browser refresh."""

    call_id: str
    tool: str
    args: dict[str, Any]


class DraftBlocked(Schema):
    """Why the draft can't be generated yet: it is built from confirmed data only, never guessed."""

    unconfirmed_fields: list[str]
    missing_placeholders: list[str]
    open_legal_questions: list[int]
