"""The dashboard, cases and bookings (docs/product.md sections 3, 5). Login is in auth.py. Owner: Seceac."""

from datetime import date

from fastapi import APIRouter

from app.api.deps import NOT_LOGGED_IN, CurrentUser
from app.api.stub import NOT_BUILT, not_built
from app.db import SessionDep
from app.schemas.case import Booking, BookingCreate, Case, CaseSummary, Dashboard, Invite, PartyFacts, Slot
from app.services import cases

router = APIRouter(responses=NOT_BUILT)
OWNER = "Seceac"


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


@router.get("/slots", tags=["bookings"])
async def free_slots(start: date, end: date) -> list[Slot]:
    """Free 1-hour slots in the notary's working hours (Mon-Fri 9-17)."""
    not_built(OWNER)


@router.post("/bookings", tags=["bookings"], status_code=201)
async def request_booking(body: BookingCreate) -> Booking:
    not_built(OWNER)


@router.get("/bookings", tags=["bookings"])
async def list_bookings() -> list[Booking]:
    not_built(OWNER)


@router.post("/bookings/{booking_id}/accept", tags=["bookings"])
async def accept_booking(booking_id: int) -> Case:
    """Notary only: accepting creates the case."""
    not_built(OWNER)


@router.post("/bookings/{booking_id}/decline", tags=["bookings"])
async def decline_booking(booking_id: int) -> Booking:
    not_built(OWNER)


@router.post("/cases/{case_id}/invite", tags=["cases"], status_code=201)
async def invite_other_party(case_id: int) -> Invite:
    """The booking party invites the other one (product.md 3, step 1)."""
    not_built(OWNER)


@router.post("/invites/{token}/accept", tags=["cases"])
async def accept_invite(token: str) -> Case:
    """The logged-in user joins the case as the invited party."""
    not_built(OWNER)


@router.put("/cases/{case_id}/parties/me/facts", tags=["cases"])
async def set_my_facts(case_id: int, body: PartyFacts) -> Case:
    """Each party answers for themselves; the checklist is rebuilt from these facts."""
    not_built(OWNER)
