"""The case workspace: documents, fields, checks, requests, legal questions, drafts, and the agents' actions
(docs/product.md sections 3-5). Owners: Seceac (data and endpoints), Vlad (agent runs and approvals)."""

from typing import Annotated

from fastapi import APIRouter, Form, UploadFile

from app.api.deps import NOT_LOGGED_IN, CurrentUser
from app.api.stub import NOT_BUILT, not_built
from app.db import SessionDep
from app.models.enums import Actor, DocParty, DocType
from app.schemas.document import (
    AgentAction,
    CaseField,
    ChecklistItem,
    CheckResult,
    Confirmed,
    DocRequest,
    DocRequestAnswer,
    DocRequestCreate,
    Document,
    Draft,
    DraftBlocked,
    DraftSendBack,
    ExtractedField,
    LegalDecision,
    LegalQuestion,
    PendingApproval,
)
from app.services import checks, reading

router = APIRouter(responses=NOT_BUILT)
CASE_ACCESS = {
    **NOT_LOGGED_IN,
    403: {"description": "Not allowed for this role"},
    404: {"description": "No such case, or not yours"},
}
SECEAC, VLAD = "Seceac", "Vlad"


@router.get("/cases/{case_id}/checklist", tags=["documents"])
async def checklist(case_id: int) -> list[ChecklistItem]:
    """The requirement rows that apply to this case's facts, with what is uploaded."""
    not_built(SECEAC)


@router.get("/cases/{case_id}/documents", tags=["documents"])
async def list_documents(case_id: int) -> list[Document]:
    not_built(SECEAC)


@router.post("/cases/{case_id}/documents", tags=["documents"], status_code=201)
async def upload_document(
    case_id: int, file: UploadFile, doc_type: Annotated[DocType, Form()], party: Annotated[DocParty, Form()]
) -> Document:
    """Stores a new version when the case already has this document; starts an office agent run."""
    not_built(SECEAC)


@router.get("/documents/{document_id}/file", tags=["documents"])
async def document_file(document_id: int) -> None:
    """The uploaded file itself."""
    not_built(SECEAC)


@router.get("/documents/{document_id}/fields", tags=["documents"], responses=CASE_ACCESS)
async def document_fields(document_id: int, user: CurrentUser, db: SessionDep) -> list[ExtractedField]:
    """Every value read from one document, with page and quote: for showing two documents side by side."""
    return await reading.document_fields(db, actor=Actor(user.role), user=user, document_id=document_id)


@router.get("/cases/{case_id}/fields", tags=["fields"])
async def list_fields(case_id: int) -> list[CaseField]:
    not_built(SECEAC)


@router.post("/fields/{field_id}/confirm", tags=["fields"])
async def confirm_field(field_id: int) -> CaseField:
    """Notary only."""
    not_built(SECEAC)


@router.post("/cases/{case_id}/fields/confirm-clean", tags=["fields"])
async def confirm_clean_fields(case_id: int) -> Confirmed:
    """Notary only: every clean field in one click."""
    not_built(SECEAC)


@router.get("/cases/{case_id}/checks", tags=["checks"], responses=CASE_ACCESS)
async def list_checks(case_id: int, user: CurrentUser, db: SessionDep) -> list[CheckResult]:
    """The stored results of the 7 checks, each with the document versions it read."""
    return await checks.list_checks(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post("/cases/{case_id}/checks/run", tags=["checks"], responses=CASE_ACCESS)
async def run_checks(case_id: int, user: CurrentUser, db: SessionDep) -> list[CheckResult]:
    """Runs the 7 checks on the case's current documents and replaces the stored results."""
    return await checks.run_checks(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.get("/cases/{case_id}/requests", tags=["requests"])
async def list_requests(case_id: int) -> list[DocRequest]:
    not_built(SECEAC)


@router.post("/cases/{case_id}/requests", tags=["requests"], status_code=201)
async def create_request(case_id: int, body: DocRequestCreate) -> DocRequest:
    not_built(SECEAC)


@router.post("/requests/{request_id}/answer", tags=["requests"])
async def answer_request(request_id: int, body: DocRequestAnswer) -> DocRequest:
    not_built(SECEAC)


@router.get("/cases/{case_id}/legal-questions", tags=["legal questions"])
async def list_legal_questions(case_id: int) -> list[LegalQuestion]:
    not_built(SECEAC)


@router.post("/legal-questions/{question_id}/decide", tags=["legal questions"])
async def decide_legal_question(question_id: int, body: LegalDecision) -> LegalQuestion:
    """Notary only."""
    not_built(SECEAC)


@router.post(
    "/cases/{case_id}/drafts",
    tags=["drafts"],
    status_code=201,
    responses={409: {"model": DraftBlocked, "description": "Not ready: what is missing"}},
)
async def generate_draft(case_id: int) -> Draft:
    """From confirmed data only; a missing placeholder fails the generation, it is never guessed."""
    not_built(SECEAC)


@router.get("/cases/{case_id}/drafts/current", tags=["drafts"])
async def current_draft(case_id: int) -> Draft:
    not_built(SECEAC)


@router.post("/drafts/{draft_id}/approve", tags=["drafts"])
async def approve_draft(draft_id: int) -> Draft:
    """Notary only: locks the data the draft was built from."""
    not_built(SECEAC)


@router.post("/drafts/{draft_id}/send-back", tags=["drafts"])
async def send_back_draft(draft_id: int, body: DraftSendBack) -> Draft:
    not_built(SECEAC)


@router.get("/drafts/{draft_id}/file", tags=["drafts"])
async def draft_file(draft_id: int) -> None:
    """The Word file, for the notary's final edits."""
    not_built(SECEAC)


@router.get("/agent-actions", tags=["agents"], responses=CASE_ACCESS)
async def list_agent_actions(user: CurrentUser, db: SessionDep, case_id: int | None = None) -> list[AgentAction]:
    """The audit trail: every agent action on the notary's cases, newest first."""
    return await reading.list_agent_actions(db, user=user, case_id=case_id)


@router.get("/agent/approvals", tags=["agents"])
async def pending_approvals(thread_id: str) -> list[PendingApproval]:
    """Paused tool calls in this AG-UI thread, so the UI shows open approvals again after a refresh."""
    not_built(VLAD)
