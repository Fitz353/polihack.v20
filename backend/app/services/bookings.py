"""Booking a slot, accepting it into a case, inviting the other party, and each party's own facts (product.md 3,
steps 1-2). REST, the agents' tools, A2A and MCP call these functions; they enforce the policy and the scope."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import AppUser, BookingRequest, CaseFile, CaseParty
from app.models.enums import Actor, BookingStatus, CaseStatus, ContractType, PartyRole, Role
from app.policy import AGENTS, Capability, PermissionDenied, check
from app.schemas.case import Booking, BookingCreate, Case, Invite, Slot
from app.services.cases import get_case, visible_case
from app.services.checks import CaseNotFound

SLOT = timedelta(hours=1)
MAX_RANGE_DAYS = 31
INVITE_DAYS = 7
# Facts about the apartment, not a person: the checklist reads them from facts["property"]; only the seller answers.
PROPERTY_FACTS = frozenset({"mortgage", "acquired_during_marriage"})
OTHER = {PartyRole.SELLER: PartyRole.BUYER, PartyRole.BUYER: PartyRole.SELLER}
# One lock for everything that takes a slot, so two requests can't both get the same one.
SLOT_LOCK = 7_310_001

_invites = URLSafeTimedSerializer(settings.session_secret, salt="notarly-invite")

# Mon-Fri 9-17 Romanian time, computed by Postgres (it knows the summer time switch; Windows Python has no tzdata).
_WORKING_HOURS = text("""
    SELECT timezone('Europe/Bucharest', t) AS start
    FROM generate_series(CAST(:first AS timestamp), CAST(:last AS timestamp), interval '1 hour') AS t
    WHERE extract(isodow FROM t) <= 5 AND extract(hour FROM t) BETWEEN 9 AND 16
    ORDER BY t
""")


class BookingRejected(ValueError):
    """Not a valid booking, invite or answer; the message says why, for the user or the model."""


class BookingConflict(ValueError):
    """The slot, the booking or the party role is no longer available."""


def _allow(actor: Actor, user: AppUser, capability: Capability, approved: bool = False) -> None:
    check(actor, capability, on_behalf_of=user.role if actor in AGENTS else None, approved=approved)


async def _lock_slots(db: AsyncSession) -> None:
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": SLOT_LOCK})


def _out(row: BookingRequest) -> Booking:
    return Booking.model_validate(row)


async def free_slots(db: AsyncSession, *, start: date, end: date) -> list[Slot]:
    """Free 1-hour slots from start to end (both included, local dates), not in the past, not taken by an open
    case's appointment or a pending booking."""
    if end < start or (end - start).days >= MAX_RANGE_DAYS:
        raise BookingRejected(f"The range must run forward and cover at most {MAX_RANGE_DAYS} days")
    first, last = datetime.combine(start, datetime.min.time()), datetime.combine(end, datetime.max.time())
    starts = list((await db.execute(_WORKING_HOURS, {"first": first, "last": last})).scalars())
    if not starts:
        return []
    window = (starts[0] - SLOT, starts[-1] + SLOT)
    taken = list(
        await db.scalars(
            select(CaseFile.appointment_at).where(
                CaseFile.status == CaseStatus.OPEN, CaseFile.appointment_at.between(*window)
            )
        )
    )
    taken += list(
        await db.scalars(
            select(BookingRequest.slot_start).where(
                BookingRequest.status == BookingStatus.PENDING, BookingRequest.slot_start.between(*window)
            )
        )
    )
    now = datetime.now(UTC)
    return [
        Slot(start=s, end=s + SLOT)
        for s in starts
        if s > now and not any(t is not None and s - SLOT < t < s + SLOT for t in taken)
    ]


async def _slot_is_free(db: AsyncSession, slot_start: datetime) -> bool:
    if slot_start.tzinfo is None:
        raise BookingRejected("The slot needs a time zone")
    day = slot_start.astimezone(UTC).date()  # the local date is this day or the next
    slots = await free_slots(db, start=day - timedelta(days=1), end=day + timedelta(days=1))
    return any(s.start == slot_start for s in slots)


async def request_booking(
    db: AsyncSession, *, actor: Actor, user: AppUser, body: BookingCreate, approved: bool = False
) -> Booking:
    """A seller or buyer (or their assistant) asks for a free slot; the notary accepts or declines it."""
    _allow(actor, user, Capability.REQUEST_BOOKING, approved)
    if user.role == Role.NOTARY:
        raise PermissionDenied(actor, Capability.REQUEST_BOOKING, "only a seller or a buyer books")
    await _lock_slots(db)
    if not await _slot_is_free(db, body.slot_start):
        raise BookingConflict("That slot isn't free")
    row = BookingRequest(
        requested_by_id=user.id,
        party_role=body.party_role,
        contract_type=ContractType.APARTMENT_SALE,
        property_type=body.property_type,
        slot_start=body.slot_start,
        answers=body.answers,
        status=BookingStatus.PENDING,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def list_bookings(db: AsyncSession, *, user: AppUser) -> list[Booking]:
    """The notary sees every pending request (one office); a seller or buyer every request of their own."""
    query = select(BookingRequest)
    if user.role == Role.NOTARY:
        query = query.where(BookingRequest.status == BookingStatus.PENDING)
    else:
        query = query.where(BookingRequest.requested_by_id == user.id)
    return [_out(b) for b in await db.scalars(query.order_by(BookingRequest.slot_start, BookingRequest.id))]


async def _pending(db: AsyncSession, booking_id: int) -> BookingRequest:
    row = await db.get(BookingRequest, booking_id, with_for_update=True)
    if row is None:
        raise CaseNotFound(booking_id)
    if row.status != BookingStatus.PENDING:
        raise BookingConflict(f"This booking is already {row.status}")
    return row


async def _next_number(db: AsyncSession, year: int) -> str:
    prefix = f"NTR-{year}-"
    numbers = await db.scalars(select(CaseFile.number).where(CaseFile.number.startswith(prefix)))
    used = [int(n.removeprefix(prefix)) for n in numbers if n.removeprefix(prefix).isdigit()]
    return f"{prefix}{max(used, default=0) + 1:03d}"


def _booking_facts(row: BookingRequest) -> dict[str, Any]:
    """Only yes/no answers become facts; the seller's answers about the apartment go under "property"."""
    facts: dict[str, Any] = {}
    for key, value in row.answers.items():
        if isinstance(value, bool):
            group = "property" if key in PROPERTY_FACTS and row.party_role == PartyRole.SELLER else row.party_role
            facts.setdefault(str(group), {})[key] = value
    return facts


async def accept_booking(db: AsyncSession, *, actor: Actor, user: AppUser, booking_id: int) -> Case:
    """The notary, in the UI only: creates the case with the requester as its first party."""
    _allow(actor, user, Capability.ACCEPT_BOOKING)
    await _lock_slots(db)
    row = await _pending(db, booking_id)
    now = datetime.now(UTC)
    case = CaseFile(
        number=await _next_number(db, now.year),
        contract_type=row.contract_type,
        property_type=row.property_type,
        status=CaseStatus.OPEN,
        appointment_at=row.slot_start,
        notary_id=user.id,
        facts=_booking_facts(row),
    )
    db.add(case)
    await db.flush()
    db.add(CaseParty(case_id=case.id, user_id=row.requested_by_id, party_role=row.party_role))
    row.status, row.case_id, row.decided_at = BookingStatus.ACCEPTED, case.id, now
    await db.commit()
    return await get_case(db, user=user, case_id=case.id)


async def decline_booking(db: AsyncSession, *, actor: Actor, user: AppUser, booking_id: int) -> Booking:
    _allow(actor, user, Capability.ACCEPT_BOOKING)
    row = await _pending(db, booking_id)
    row.status, row.decided_at = BookingStatus.DECLINED, datetime.now(UTC)
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def _my_role(db: AsyncSession, actor: Actor, user: AppUser, case_id: int, capability: Capability) -> PartyRole:
    _, role = await visible_case(db, user, case_id)
    if role is None:
        raise PermissionDenied(actor, capability, "only the seller or the buyer of the case")
    return role


async def invite(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> Invite:
    """A party of the case invites the other side with a signed link, valid for 7 days."""
    _allow(actor, user, Capability.REQUEST_BOOKING)
    role = OTHER[await _my_role(db, actor, user, case_id, Capability.REQUEST_BOOKING)]
    taken = await db.scalar(select(CaseParty.id).where(CaseParty.case_id == case_id, CaseParty.party_role == role))
    if taken is not None:
        raise BookingConflict(f"The case already has a {role}")
    token = _invites.dumps({"case_id": case_id, "party_role": str(role)})
    expires = datetime.now(UTC) + timedelta(days=INVITE_DAYS)
    return Invite(party_role=role, url=f"/invite/{token}", expires_at=expires)


async def accept_invite(db: AsyncSession, *, actor: Actor, user: AppUser, token: str) -> Case:
    """The logged-in seller or buyer joins the case as the invited side."""
    _allow(actor, user, Capability.REQUEST_BOOKING)
    try:
        data = _invites.loads(token, max_age=int(timedelta(days=INVITE_DAYS).total_seconds()))
        case_id, role = int(data["case_id"]), PartyRole(data["party_role"])
    except SignatureExpired as error:
        raise BookingRejected("This invite has expired") from error
    except (BadSignature, KeyError, TypeError, ValueError) as error:
        raise BookingRejected("Not a valid invite link") from error
    if user.role != role:
        raise PermissionDenied(actor, Capability.REQUEST_BOOKING, f"this invite is for the {role}")
    case = await db.get(CaseFile, case_id, with_for_update=True)
    if case is None:
        raise BookingRejected("Not a valid invite link")
    query = select(CaseParty.user_id, CaseParty.party_role).where(CaseParty.case_id == case_id)
    parties = [(uid, r) for uid, r in await db.execute(query)]
    if any(uid == user.id for uid, _ in parties):
        raise BookingConflict("You are already a party to this case")
    if any(r == role for _, r in parties):
        raise BookingConflict(f"The case already has a {role}")
    db.add(CaseParty(case_id=case_id, user_id=user.id, party_role=role))
    await db.commit()
    return await get_case(db, user=user, case_id=case_id)


async def set_my_facts(
    db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int, facts: dict[str, bool | str], approved: bool = False
) -> Case:
    """A party's own answers, merged into theirs; the apartment's (PROPERTY_FACTS) only from the seller. The
    checklist reads the facts live."""
    _allow(actor, user, Capability.ANSWER_REQUEST, approved)
    role = await _my_role(db, actor, user, case_id, Capability.ANSWER_REQUEST)
    own = {k: v for k, v in facts.items() if k not in PROPERTY_FACTS}
    about_property = {k: v for k, v in facts.items() if k in PROPERTY_FACTS}
    if about_property and role != PartyRole.SELLER:
        raise BookingRejected(f"Only the seller answers about the apartment ({', '.join(sorted(about_property))})")
    case = await db.get(CaseFile, case_id, with_for_update=True)
    if case is None:
        raise CaseNotFound(case_id)
    merged = dict(case.facts)
    merged[str(role)] = {**merged.get(str(role), {}), **own}
    if about_property:
        merged["property"] = {**merged.get("property", {}), **about_property}
    case.facts = merged  # a new dict, so SQLAlchemy sees the JSONB change
    await db.commit()
    return await get_case(db, user=user, case_id=case_id)
