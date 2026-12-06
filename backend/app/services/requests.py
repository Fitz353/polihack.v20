"""Requests to the clients: a missing or unclear document, or a question (product.md 3, step 5). They appear in
the app for the addressee and their assistant; nothing is emailed or texted (product.md 7)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppUser, CaseParty, DocRequest, Document
from app.models.enums import Actor, PartyRole, RequestKind, RequestStatus
from app.policy import AGENTS, Capability, PermissionDenied, check
from app.schemas.document import DocRequest as DocRequestOut
from app.schemas.document import DocRequestAnswer, DocRequestCreate
from app.services.cases import OWN_DOCS, visible_case
from app.services.checks import CaseNotFound, own_case


class RequestRejected(ValueError):
    """The request or the answer can't be stored as sent; the message says why, for the user or the model."""


def _allow(actor: Actor, user: AppUser, capability: Capability, approved: bool = False) -> None:
    check(actor, capability, on_behalf_of=user.role if actor in AGENTS else None, approved=approved)


async def party_user_id(db: AsyncSession, case_id: int, role: PartyRole) -> int:
    """The user who is the seller or the buyer of the case: the agent names a side, never a user id."""
    user_id = await db.scalar(
        select(CaseParty.user_id).where(CaseParty.case_id == case_id, CaseParty.party_role == role)
    )
    if user_id is None:
        raise RequestRejected(f"The case has no {role} yet")
    return user_id


async def create_request(
    db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int, body: DocRequestCreate, approved: bool = False
) -> DocRequestOut:
    """The notary, or the office agent for them. Only to a party of the case."""
    _allow(actor, user, Capability.CREATE_REQUEST, approved)
    await own_case(db, user, case_id)
    if not body.message.strip():
        raise RequestRejected("A request needs a message")
    if body.kind == RequestKind.DOCUMENT and body.doc_type is None:
        raise RequestRejected("A document request needs the document type")
    party = await db.scalar(
        select(CaseParty.id).where(CaseParty.case_id == case_id, CaseParty.user_id == body.to_user_id)
    )
    if party is None:
        raise RequestRejected("Requests go only to the seller or the buyer of this case")
    row = DocRequest(
        case_id=case_id,
        to_user_id=body.to_user_id,
        created_by_actor=actor,
        kind=body.kind,
        doc_type=body.doc_type,
        message=body.message.strip(),
        due_at=body.due_at,
    )
    db.add(row)
    await db.commit()
    return DocRequestOut.model_validate(row)


async def list_requests(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[DocRequestOut]:
    """The notary sees every request of the case; a seller or buyer only the ones addressed to them."""
    _allow(actor, user, Capability.READ_DOCUMENTS)
    _, role = await visible_case(db, user, case_id)
    query = select(DocRequest).where(DocRequest.case_id == case_id)
    if role is not None:
        query = query.where(DocRequest.to_user_id == user.id)
    rows = await db.scalars(query.order_by(DocRequest.id.desc()))
    return [DocRequestOut.model_validate(r) for r in rows]


async def answer_request(
    db: AsyncSession,
    *,
    actor: Actor,
    user: AppUser,
    request_id: int,
    answer: DocRequestAnswer,
    approved: bool = False,
) -> DocRequestOut:
    """Only the addressee (or their assistant, with their OK), once. The answer is a text, an uploaded document of
    their own side, or both."""
    _allow(actor, user, Capability.ANSWER_REQUEST, approved)
    row = await db.get(DocRequest, request_id, with_for_update=True)
    if row is None or row.to_user_id != user.id:
        raise CaseNotFound(request_id)
    if row.status != RequestStatus.OPEN:
        raise RequestRejected(f"This request is already {row.status}")
    text = (answer.answer_text or "").strip() or None
    if text is None and answer.answer_document_id is None:
        raise RequestRejected("An answer needs a text or a document")
    if answer.answer_document_id is not None:
        _, role = await visible_case(db, user, row.case_id)
        document = await db.get(Document, answer.answer_document_id)
        if document is None or document.case_id != row.case_id or role is None or document.party not in OWN_DOCS[role]:
            raise PermissionDenied(actor, Capability.ANSWER_REQUEST, "the document isn't one of yours in this case")
    row.answer_text, row.answer_document_id = text, answer.answer_document_id
    row.status, row.answered_at = RequestStatus.ANSWERED, datetime.now(UTC)
    await db.commit()
    return DocRequestOut.model_validate(row)
