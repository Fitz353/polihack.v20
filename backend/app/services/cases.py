"""Cases, their checklist and documents, and the notary's dashboard (product.md 3, 5). REST, the agents' tools and
MCP call these functions; they enforce the policy and scope every read to the caller's own cases."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import ColumnElement, Select, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.checks.inputs import DocView
from app.checks.requirements import applies
from app.checks.rules import valid_until
from app.models import (
    AgentAction,
    AppUser,
    BookingRequest,
    CaseField,
    CaseFile,
    CaseParty,
    CheckResult,
    DocRequest,
    Document,
    Draft,
    LegalQuestion,
)
from app.models.enums import (
    Actor,
    BookingStatus,
    CaseStatus,
    CheckKey,
    CheckStatus,
    DocParty,
    DraftStatus,
    FieldStatus,
    LegalQuestionStatus,
    PartyRole,
    Role,
    ValidityKind,
)
from app.policy import AGENTS, Capability, PermissionDenied, check
from app.schemas.case import AgentSummary, Case, CaseSummary, Dashboard, NeedsYou, Party
from app.schemas.document import ChecklistItem
from app.schemas.document import Document as DocumentOut
from app.services.checks import CaseNotFound, snapshot

# Which documents a party brings: their own and their spouse's (product.md 4).
OWN_DOCS = {
    PartyRole.SELLER: {DocParty.SELLER, DocParty.SELLER_SPOUSE},
    PartyRole.BUYER: {DocParty.BUYER, DocParty.BUYER_SPOUSE},
}
AGENT_WINDOW = timedelta(hours=24)


def _allow(actor: Actor, user: AppUser, capability: Capability) -> None:
    check(actor, capability, on_behalf_of=user.role if actor in AGENTS else None)


async def _party_role(db: AsyncSession, user: AppUser, case_id: int) -> PartyRole | None:
    return await db.scalar(
        select(CaseParty.party_role).where(CaseParty.case_id == case_id, CaseParty.user_id == user.id)
    )


async def visible_case(db: AsyncSession, user: AppUser, case_id: int) -> tuple[CaseFile, PartyRole | None]:
    """The case if the caller is its notary or one of its parties, with their party role (None for the notary)."""
    case = await db.get(CaseFile, case_id)
    if case is not None and user.role == Role.NOTARY and case.notary_id == user.id:
        return case, None
    role = await _party_role(db, user, case_id) if case is not None and user.role != Role.NOTARY else None
    if case is None or role is None:
        raise CaseNotFound(case_id)
    return case, role


async def _parties(db: AsyncSession, case_ids: Sequence[int]) -> dict[int, list[Party]]:
    rows = await db.execute(
        select(CaseParty.case_id, CaseParty.user_id, AppUser.display_name, CaseParty.party_role)
        .join(AppUser, AppUser.id == CaseParty.user_id)
        .where(CaseParty.case_id.in_(case_ids))
        .order_by(CaseParty.id)
    )
    found: dict[int, list[Party]] = {}
    for case_id, user_id, name, role in rows:
        found.setdefault(case_id, []).append(Party(user_id=user_id, display_name=name, party_role=role))
    return found


def reason(case: CaseFile, results: Sequence[CheckResult]) -> str:
    """The dashboard's one line, from the stored check results (never a guess: no results says so)."""
    if case.status != CaseStatus.OPEN:
        return case.status.capitalize()
    if not results:
        return "Not checked yet"
    by_status: dict[CheckStatus, list[CheckResult]] = {}
    for r in results:
        by_status.setdefault(r.status, []).append(r)
    for status, label in (
        (CheckStatus.CONFLICT, "Conflict"),
        (CheckStatus.MISSING, "Missing"),
        (CheckStatus.OUT_OF_DATE, "Out of date"),
        (CheckStatus.NEEDS_REVIEW, "Needs review"),
    ):
        if found := by_status.get(status):
            if status == CheckStatus.MISSING:
                completeness = next((r for r in found if r.check_key == CheckKey.COMPLETENESS), None)
                docs = [m["doc_type"] for m in completeness.details.get("missing", [])] if completeness else []
                if docs:
                    more = f" +{len(docs) - 2}" if len(docs) > 2 else ""
                    return f"Blocked: {', '.join(docs[:2])}{more} missing"
            return f"{label}: {', '.join(r.check_key for r in found)}"
    return "Ready" if len(results) == len(CheckKey) else "Not checked yet"


async def _summaries(db: AsyncSession, cases: Sequence[CaseFile]) -> list[tuple[CaseFile, CaseSummary]]:
    ids = [c.id for c in cases]
    parties = await _parties(db, ids)
    results: dict[int, list[CheckResult]] = {}
    for r in await db.scalars(select(CheckResult).where(CheckResult.case_id.in_(ids)).order_by(CheckResult.id)):
        results.setdefault(r.case_id, []).append(r)
    return [
        (
            c,
            CaseSummary(
                id=c.id,
                number=c.number,
                status=c.status,
                appointment_at=c.appointment_at,
                parties=parties.get(c.id, []),
                reason=reason(c, results.get(c.id, [])),
            ),
        )
        for c in cases
    ]


def _full(case: CaseFile, summary: CaseSummary) -> Case:
    return Case(
        **summary.model_dump(),
        contract_type=case.contract_type,
        property_type=case.property_type,
        notary_id=case.notary_id,
        facts=case.facts,
    )


def _ordered(query: Select[CaseFile]) -> Select[CaseFile]:  # appointments first, soonest first
    return query.order_by(CaseFile.appointment_at.asc().nulls_last(), CaseFile.id)


async def list_cases(db: AsyncSession, *, user: AppUser) -> list[CaseSummary]:
    """The notary's own cases; a seller or buyer only the cases they are a party to."""
    query = select(CaseFile)
    if user.role == Role.NOTARY:
        query = query.where(CaseFile.notary_id == user.id)
    else:
        query = query.join(CaseParty, CaseParty.case_id == CaseFile.id).where(CaseParty.user_id == user.id)
    cases = list(await db.scalars(_ordered(query)))
    return [summary for _, summary in await _summaries(db, cases)]


async def get_case(db: AsyncSession, *, user: AppUser, case_id: int) -> Case:
    case, _ = await visible_case(db, user, case_id)
    [(case, summary)] = await _summaries(db, [case])
    return _full(case, summary)


def _expired(kind: ValidityKind, amount: int | None, doc: DocView, on: date) -> bool:
    if kind == ValidityKind.NONE:
        return False
    try:
        return valid_until(kind, amount, doc) < on
    except KeyError, ValueError:
        return False  # the date wasn't read: the expiry check reports it, the checklist doesn't guess


async def checklist(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[ChecklistItem]:
    """The rows that apply to the case's facts (rows waiting on an unanswered question are left out: the
    completeness check lists them). A seller or buyer sees only the documents their side brings."""
    _allow(actor, user, Capability.READ_DOCUMENTS)
    case, role = await visible_case(db, user, case_id)
    snap = await snapshot(db, case)
    on = snap.appointment_on or datetime.now(UTC).date()
    items = []
    for req in snap.requirements:
        if applies(req, snap.facts, snap.property_type) is not True:
            continue
        if role is not None and req.from_party not in OWN_DOCS[role]:
            continue
        doc = snap.document(req.doc_type, req.from_party)
        status = "missing" if doc is None else "uploaded"
        if doc is not None and _expired(req.validity_kind, req.validity_amount, doc, on):
            status = "expired"
        items.append(
            ChecklistItem(
                doc_type=req.doc_type,
                from_party=req.from_party,
                phase=req.phase,
                validity_kind=req.validity_kind,
                validity_amount=req.validity_amount,
                status=status,
                document_id=doc.id if doc else None,
            )
        )
    return items


async def list_documents(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[DocumentOut]:
    """Every version, newest first per document. A seller or buyer sees only their side's documents."""
    _allow(actor, user, Capability.READ_DOCUMENTS)
    _, role = await visible_case(db, user, case_id)
    query = select(Document).where(Document.case_id == case_id)
    if role is not None:
        query = query.where(Document.party.in_(OWN_DOCS[role]))
    rows = await db.scalars(query.order_by(Document.doc_type, Document.party, Document.version.desc()))
    return [DocumentOut.model_validate(d) for d in rows]


def _outside_hours(column: InstrumentedAttribute[datetime]) -> ColumnElement[bool]:
    """Outside the notary's working hours (Mon-Fri 9-17, Romanian time; Postgres knows the time zone)."""
    local = func.timezone("Europe/Bucharest", column)
    return (extract("isodow", local) > 5) | (extract("hour", local) < 9) | (extract("hour", local) >= 17)


async def dashboard(db: AsyncSession, *, user: AppUser) -> Dashboard:
    """What waits on the notary, the upcoming appointments, and what the agents did in the last 24 hours."""
    if user.role != Role.NOTARY:
        raise PermissionDenied(Actor(user.role), Capability.READ_DOCUMENTS, "only the notary has a dashboard")
    mine = select(CaseFile.id).where(CaseFile.notary_id == user.id).scalar_subquery()
    needs: list[NeedsYou] = []

    bookings = await db.execute(
        select(BookingRequest, _outside_hours(BookingRequest.created_at))
        .where(BookingRequest.status == BookingStatus.PENDING)
        .order_by(BookingRequest.slot_start)
    )
    for b, outside in bookings:
        needs.append(
            NeedsYou(
                kind="booking",
                ref_id=b.id,
                case_id=None,
                title=f"Booking request: {b.property_type}",
                appointment_at=b.slot_start,
                outside_hours=outside,
            )
        )

    fields = await db.execute(
        select(CaseFile, func.count(CaseField.id), func.bool_or(_outside_hours(CaseField.created_at)))
        .join(CaseField, CaseField.case_id == CaseFile.id)
        .where(CaseFile.id.in_(mine), CaseField.status == FieldStatus.UNCONFIRMED)
        .group_by(CaseFile.id)
    )
    for c, count, outside in fields:
        needs.append(
            NeedsYou(
                kind="fields_to_confirm",
                ref_id=c.id,
                case_id=c.id,
                title=f"{c.number}: {count} values to confirm",
                appointment_at=c.appointment_at,
                outside_hours=bool(outside),
            )
        )

    questions = await db.execute(
        select(LegalQuestion, CaseFile, _outside_hours(LegalQuestion.created_at))
        .join(CaseFile, CaseFile.id == LegalQuestion.case_id)
        .where(CaseFile.id.in_(mine), LegalQuestion.status == LegalQuestionStatus.OPEN)
    )
    for q, c, outside in questions:
        needs.append(
            NeedsYou(
                kind="legal_question",
                ref_id=q.id,
                case_id=c.id,
                title=f"{c.number}: {q.question}",
                appointment_at=c.appointment_at,
                outside_hours=outside,
            )
        )

    drafts = await db.execute(
        select(Draft, CaseFile, _outside_hours(Draft.created_at))
        .join(CaseFile, CaseFile.id == Draft.case_id)
        .where(CaseFile.id.in_(mine), Draft.status == DraftStatus.GENERATED)
    )
    for d, c, outside in drafts:
        needs.append(
            NeedsYou(
                kind="draft_to_approve",
                ref_id=d.id,
                case_id=c.id,
                title=f"{c.number}: draft v{d.version} to approve",
                appointment_at=c.appointment_at,
                outside_hours=outside,
            )
        )

    now = datetime.now(UTC)
    upcoming = await db.scalars(
        _ordered(
            select(CaseFile).where(
                CaseFile.id.in_(mine), CaseFile.status == CaseStatus.OPEN, CaseFile.appointment_at >= now
            )
        )
    )
    since = now - AGENT_WINDOW
    read = await db.scalar(
        select(func.count(AgentAction.id)).where(
            AgentAction.case_id.in_(mine),
            AgentAction.tool == "read_document",
            AgentAction.error.is_(None),
            AgentAction.created_at >= since,
        )
    )
    conflicts = await db.scalar(
        select(func.count(CheckResult.id)).where(
            CheckResult.case_id.in_(mine), CheckResult.status == CheckStatus.CONFLICT
        )
    )
    requests = await db.scalar(
        select(func.count(DocRequest.id)).where(
            DocRequest.case_id.in_(mine), DocRequest.created_by_actor.in_(AGENTS), DocRequest.created_at >= since
        )
    )
    return Dashboard(
        needs_you=needs,
        upcoming=[s for _, s in await _summaries(db, list(upcoming))],
        agents=AgentSummary(
            since=since, documents_read=read or 0, conflicts_found=conflicts or 0, requests_sent=requests or 0
        ),
    )
