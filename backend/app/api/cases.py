"""The dashboard, cases and bookings (docs/product.md sections 3, 5). Login is in auth.py. Owner: Seceac."""

from collections.abc import Awaitable
from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.api.deps import NOT_LOGGED_IN, CurrentUser
from app.db import SessionDep
from app.models.enums import Actor
from app.schemas.case import Booking, BookingCreate, Case, CaseSummary, Dashboard, Invite, PartyFacts, Slot
from app.services import bookings, cases

router = APIRouter()


@router.get("/dashboard", tags=["cases"], responses={**NOT_LOGGED_IN, 403: {"description": "Notary only"}})
async def dashboard(db: SessionDep, user: CurrentUser) -> Dashboard:
    """The notary's dashboard: what needs them, upcoming appointments, what the agents did."""
    return await cases.dashboard(db, user=user)


@router.get("/cases", tags=["cases"], responses=NOT_LOGGED_IN)
async def list_cases(db: SessionDep, user: CurrentUser) -> list[CaseSummary]:
    """The notary sees their own cases; a seller or buyer only the cases they are a party to."""
    return await cases.list_cases(db, user=user)


@router.get(
    "/cases/{case_id}", tags=["cases"], responses={**NOT_LOGGED_IN, 404: {"description": "No such case, or not yours"}}
)
async def get_case(case_id: int, db: SessionDep, user: CurrentUser) -> Case:
    return await cases.get_case(db, user=user, case_id=case_id)


CASE_ACCESS = {
    **NOT_LOGGED_IN,
    403: {"description": "Not allowed for this role"},
    404: {"description": "No such case or booking, or not yours"},
}
BAD = {400: {"description": "Not valid; the detail says why"}}
TAKEN = {409: {"description": "The slot, booking or party role is no longer available"}}


async def _mapped[T](call: Awaitable[T]) -> T:
    """The service's validation errors as 400 and 409."""
    try:
        return await call
    except bookings.BookingRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    except bookings.BookingConflict as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.get("/slots", tags=["bookings"], responses={**NOT_LOGGED_IN, 400: {"description": "Bad range (max 31 days)"}})
async def free_slots(start: date, end: date, db: SessionDep, _user: CurrentUser) -> list[Slot]:
    """Free 1-hour slots in the notary's working hours (Mon-Fri 9-17, Romanian time), from start to end."""
    return await _mapped(bookings.free_slots(db, start=start, end=end))


@router.post("/bookings", tags=["bookings"], status_code=201, responses={**CASE_ACCESS, **BAD, **TAKEN})
async def request_booking(body: BookingCreate, db: SessionDep, user: CurrentUser) -> Booking:
    """A seller or buyer asks for a free slot; 409 when it is taken."""
    return await _mapped(bookings.request_booking(db, actor=Actor(user.role), user=user, body=body))


@router.get("/bookings", tags=["bookings"], responses=NOT_LOGGED_IN)
async def list_bookings(db: SessionDep, user: CurrentUser) -> list[Booking]:
    """The notary sees the pending requests; a seller or buyer their own."""
    return await bookings.list_bookings(db, user=user)


@router.post("/bookings/{booking_id}/accept", tags=["bookings"], responses={**CASE_ACCESS, **TAKEN})
async def accept_booking(booking_id: int, db: SessionDep, user: CurrentUser) -> Case:
    """Notary only: accepting creates the case."""
    return await _mapped(bookings.accept_booking(db, actor=Actor(user.role), user=user, booking_id=booking_id))


@router.post("/bookings/{booking_id}/decline", tags=["bookings"], responses={**CASE_ACCESS, **TAKEN})
async def decline_booking(booking_id: int, db: SessionDep, user: CurrentUser) -> Booking:
    """Notary only."""
    return await _mapped(bookings.decline_booking(db, actor=Actor(user.role), user=user, booking_id=booking_id))


@router.post("/cases/{case_id}/invite", tags=["cases"], status_code=201, responses={**CASE_ACCESS, **TAKEN})
async def invite_other_party(case_id: int, db: SessionDep, user: CurrentUser) -> Invite:
    """A party of the case invites the other one with a link valid for 7 days (product.md 3, step 1)."""
    return await _mapped(bookings.invite(db, actor=Actor(user.role), user=user, case_id=case_id))


@router.post("/invites/{token}/accept", tags=["cases"], responses={**CASE_ACCESS, **BAD, **TAKEN})
async def accept_invite(token: str, db: SessionDep, user: CurrentUser) -> Case:
    """The logged-in user joins the case as the invited party."""
    return await _mapped(bookings.accept_invite(db, actor=Actor(user.role), user=user, token=token))


@router.put("/cases/{case_id}/parties/me/facts", tags=["cases"], responses={**CASE_ACCESS, **BAD})
async def set_my_facts(case_id: int, body: PartyFacts, db: SessionDep, user: CurrentUser) -> Case:
    """Each party answers for themselves; the checklist is rebuilt from these facts."""
    return await _mapped(
        bookings.set_my_facts(db, actor=Actor(user.role), user=user, case_id=case_id, facts=body.facts)
    )
