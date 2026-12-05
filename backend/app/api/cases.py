"""Login, the dashboard, cases and bookings (docs/product.md sections 3, 5, 7). Owner: Seceac."""

from datetime import date

from fastapi import APIRouter

from app.api.stub import NOT_BUILT, not_built
from app.schemas.case import Booking, BookingCreate, Case, CaseSummary, Dashboard, Invite, Login, PartyFacts, Slot, User

router = APIRouter(responses=NOT_BUILT)
OWNER = "Seceac"


@router.post("/auth/login", tags=["auth"])
async def login(body: Login) -> User:
    """Demo login: username only, sets the session cookie. The role switcher logs in as another seeded user."""
    not_built(OWNER)


@router.post("/auth/logout", tags=["auth"], status_code=204)
async def logout() -> None:
    not_built(OWNER)


@router.get("/me", tags=["auth"])
async def me() -> User:
    not_built(OWNER)


@router.get("/dashboard", tags=["cases"])
async def dashboard() -> Dashboard:
    """The notary's dashboard: what needs them, upcoming appointments, what the agents did."""
    not_built(OWNER)


@router.get("/cases", tags=["cases"])
async def list_cases() -> list[CaseSummary]:
    """The notary sees every case; a seller or buyer only their own."""
    not_built(OWNER)


@router.get("/cases/{case_id}", tags=["cases"])
async def get_case(case_id: int) -> Case:
    not_built(OWNER)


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
