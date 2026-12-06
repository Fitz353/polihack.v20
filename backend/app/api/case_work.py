"""The case workspace: documents, fields, checks, requests, legal questions, drafts, and the agents' actions
(docs/product.md sections 3-5). Owners: Seceac (data and endpoints), Vlad (agent runs and approvals)."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import JSONResponse

from app.agent.office_run import after_upload
from app.api.deps import NOT_LOGGED_IN, CurrentUser
from app.db import SessionDep
from app.models.enums import Actor, DocParty, DocType
from app.reading import ReadingError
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
    FieldConfirm,
    LegalDecision,
    LegalQuestion,
)
from app.services import cases, checks, documents, drafts, fields, legal, reading, requests

router = APIRouter()
CASE_ACCESS = {
    **NOT_LOGGED_IN,
    403: {"description": "Not allowed for this role"},
    404: {"description": "No such case, or not yours"},
}
SECEAC, VLAD = "Seceac", "Vlad"


def after_upload_job() -> Callable[[int], Awaitable[None]]:
    """The office agent's run after an upload; tests swap it for a fake (no real model calls)."""
    return after_upload


def upload_root() -> Path:
    return reading.UPLOAD_ROOT


AfterUpload = Annotated[Callable[[int], Awaitable[None]], Depends(after_upload_job)]
UploadRoot = Annotated[Path, Depends(upload_root)]


@router.get("/cases/{case_id}/checklist", tags=["documents"], responses=CASE_ACCESS)
async def checklist(case_id: int, db: SessionDep, user: CurrentUser) -> list[ChecklistItem]:
    """The requirement rows that apply to this case's facts, with what is uploaded."""
    return await cases.checklist(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.get("/cases/{case_id}/documents", tags=["documents"], responses=CASE_ACCESS)
async def list_documents(case_id: int, db: SessionDep, user: CurrentUser) -> list[Document]:
    return await cases.list_documents(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post(
    "/cases/{case_id}/documents",
    tags=["documents"],
    status_code=201,
    responses={**CASE_ACCESS, 400: {"description": "Not a PDF, JPEG or PNG, empty, or too big"}},
)
async def upload_document(
    case_id: int,
    file: UploadFile,
    doc_type: Annotated[DocType, Form()],
    party: Annotated[DocParty, Form()],
    db: SessionDep,
    user: CurrentUser,
    background: BackgroundTasks,
    run: AfterUpload,
    root: UploadRoot,
) -> Document:
    """Stores a new version when the case already has this document; starts an office agent run."""
    data = await file.read(documents.MAX_BYTES + 1)
    try:
        stored = await documents.upload(
            db,
            actor=Actor(user.role),
            user=user,
            case_id=case_id,
            doc_type=doc_type,
            party=party,
            filename=file.filename or "",
            mime_type=file.content_type or "",
            data=data,
            root=root,
        )
    except documents.UploadRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    background.add_task(run, stored.id)
    return Document.model_validate(stored)


@router.get(
    "/documents/{document_id}/file",
    tags=["documents"],
    response_class=Response,
    responses={**CASE_ACCESS, 200: {"description": "The uploaded file", "content": {"application/octet-stream": {}}}},
)
async def document_file(document_id: int, db: SessionDep, user: CurrentUser, root: UploadRoot) -> Response:
    """The uploaded file itself."""
    try:
        document, data = await documents.file_of(
            db, actor=Actor(user.role), user=user, document_id=document_id, root=root
        )
    except ReadingError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, str(error)) from error
    disposition = f"inline; filename*=UTF-8''{quote(document.filename)}"
    return Response(data, media_type=document.mime_type, headers={"Content-Disposition": disposition})


@router.get("/documents/{document_id}/fields", tags=["documents"], responses=CASE_ACCESS)
async def document_fields(document_id: int, user: CurrentUser, db: SessionDep) -> list[ExtractedField]:
    """Every value read from one document, with page and quote: for showing two documents side by side."""
    return await reading.document_fields(db, actor=Actor(user.role), user=user, document_id=document_id)


@router.get("/cases/{case_id}/fields", tags=["fields"], responses=CASE_ACCESS)
async def list_fields(case_id: int, db: SessionDep, user: CurrentUser) -> list[CaseField]:
    """The case form: each value with the documents, pages and quotes it was read from."""
    return await fields.list_fields(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post(
    "/fields/{field_id}/confirm",
    tags=["fields"],
    responses={**CASE_ACCESS, 400: {"description": "Not a value this field was read with"}},
)
async def confirm_field(
    field_id: int, db: SessionDep, user: CurrentUser, body: FieldConfirm | None = None
) -> CaseField:
    """Notary only. With a value: one of the values the field's documents were read with (a conflict's pick)."""
    try:
        return await fields.confirm_field(
            db, actor=Actor(user.role), user=user, field_id=field_id, value=(body.value or None) if body else None
        )
    except fields.ValueNotRead as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error


@router.post("/cases/{case_id}/fields/confirm-clean", tags=["fields"], responses=CASE_ACCESS)
async def confirm_clean_fields(case_id: int, db: SessionDep, user: CurrentUser) -> Confirmed:
    """Notary only: every clean field in one click."""
    return await fields.confirm_clean(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.get("/cases/{case_id}/checks", tags=["checks"], responses=CASE_ACCESS)
async def list_checks(case_id: int, user: CurrentUser, db: SessionDep) -> list[CheckResult]:
    """The stored results of the 7 checks, each with the document versions it read."""
    return await checks.list_checks(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post("/cases/{case_id}/checks/run", tags=["checks"], responses=CASE_ACCESS)
async def run_checks(case_id: int, user: CurrentUser, db: SessionDep) -> list[CheckResult]:
    """Runs the 7 checks on the case's current documents and replaces the stored results."""
    return await checks.run_checks(db, actor=Actor(user.role), user=user, case_id=case_id)


REJECTED = {**CASE_ACCESS, 400: {"description": "Not a valid request or answer; the detail says why"}}


@router.get("/cases/{case_id}/requests", tags=["requests"], responses=CASE_ACCESS)
async def list_requests(case_id: int, db: SessionDep, user: CurrentUser) -> list[DocRequest]:
    """The notary sees every request of the case; a seller or buyer only the ones addressed to them."""
    return await requests.list_requests(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post("/cases/{case_id}/requests", tags=["requests"], status_code=201, responses=REJECTED)
async def create_request(case_id: int, body: DocRequestCreate, db: SessionDep, user: CurrentUser) -> DocRequest:
    try:
        return await requests.create_request(db, actor=Actor(user.role), user=user, case_id=case_id, body=body)
    except requests.RequestRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error


@router.post("/requests/{request_id}/answer", tags=["requests"], responses=REJECTED)
async def answer_request(request_id: int, body: DocRequestAnswer, db: SessionDep, user: CurrentUser) -> DocRequest:
    """Only the client the request is addressed to, once."""
    try:
        return await requests.answer_request(db, actor=Actor(user.role), user=user, request_id=request_id, answer=body)
    except requests.RequestRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error


@router.get("/cases/{case_id}/legal-questions", tags=["legal questions"], responses=CASE_ACCESS)
async def list_legal_questions(case_id: int, db: SessionDep, user: CurrentUser) -> list[LegalQuestion]:
    """Opened by the checks (a married party, a mortgage); only the notary decides them."""
    return await legal.list_questions(db, actor=Actor(user.role), user=user, case_id=case_id)


@router.post(
    "/legal-questions/{question_id}/decide",
    tags=["legal questions"],
    responses={**CASE_ACCESS, 409: {"description": "Already decided, or no decision text"}},
)
async def decide_legal_question(
    question_id: int, body: LegalDecision, db: SessionDep, user: CurrentUser
) -> LegalQuestion:
    """Notary only."""
    try:
        return await legal.decide(
            db, actor=Actor(user.role), user=user, question_id=question_id, decision=body.decision
        )
    except legal.DecisionRejected as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.post(
    "/cases/{case_id}/drafts",
    tags=["drafts"],
    status_code=201,
    response_model=Draft,
    responses={**CASE_ACCESS, 409: {"model": DraftBlocked, "description": "Not ready: what is missing"}},
)
async def generate_draft(case_id: int, db: SessionDep, user: CurrentUser, root: UploadRoot) -> Draft | JSONResponse:
    """From confirmed data only; a missing placeholder fails the generation, it is never guessed."""
    try:
        return await drafts.generate(db, actor=Actor(user.role), user=user, case_id=case_id, root=root)
    except drafts.NotReady as error:
        return JSONResponse(error.blocked.model_dump(), status_code=status.HTTP_409_CONFLICT)


@router.get("/cases/{case_id}/drafts/current", tags=["drafts"], responses=CASE_ACCESS)
async def current_draft(case_id: int, db: SessionDep, user: CurrentUser) -> Draft:
    """The newest draft version; 404 when there is none yet."""
    return await drafts.current(db, actor=Actor(user.role), user=user, case_id=case_id)


DECIDE = {**CASE_ACCESS, 409: {"description": "Not the newest generated draft, or no comment"}}


@router.post("/drafts/{draft_id}/approve", tags=["drafts"], responses=DECIDE)
async def approve_draft(draft_id: int, db: SessionDep, user: CurrentUser) -> Draft:
    """Notary only: locks the data the draft was built from."""
    try:
        return await drafts.approve(db, actor=Actor(user.role), user=user, draft_id=draft_id)
    except drafts.DraftStateError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.post("/drafts/{draft_id}/send-back", tags=["drafts"], responses=DECIDE)
async def send_back_draft(draft_id: int, body: DraftSendBack, db: SessionDep, user: CurrentUser) -> Draft:
    try:
        return await drafts.send_back(db, actor=Actor(user.role), user=user, draft_id=draft_id, comment=body.comment)
    except drafts.DraftStateError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get(
    "/drafts/{draft_id}/file",
    tags=["drafts"],
    response_class=Response,
    responses={**CASE_ACCESS, 200: {"description": "The Word file", "content": {DOCX: {}}}},
)
async def draft_file(draft_id: int, db: SessionDep, user: CurrentUser, root: UploadRoot) -> Response:
    """The Word file, for the notary's final edits."""
    try:
        draft, data = await drafts.file_of(db, actor=Actor(user.role), user=user, draft_id=draft_id, root=root)
    except ReadingError as error:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, str(error)) from error
    name = f"draft-v{draft.version}.docx"
    return Response(data, media_type=DOCX, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/agent-actions", tags=["agents"], responses=CASE_ACCESS)
async def list_agent_actions(user: CurrentUser, db: SessionDep, case_id: int | None = None) -> list[AgentAction]:
    """The audit trail: every agent action on the notary's cases, newest first."""
    return await reading.list_agent_actions(db, user=user, case_id=case_id)
