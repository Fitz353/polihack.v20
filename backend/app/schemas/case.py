"""Users, cases, the notary's dashboard and bookings."""

from datetime import datetime
from typing import Any, Literal

from app.models.enums import BookingStatus, CaseStatus, ContractType, PartyRole, PropertyType, Role
from app.schemas import Schema


class Login(Schema):
    username: str


class User(Schema):
    id: int
    username: str
    display_name: str
    role: Role


class Party(Schema):
    user_id: int
    display_name: str
    party_role: PartyRole


class CaseSummary(Schema):
    id: int
    number: str
    status: CaseStatus
    appointment_at: datetime | None
    parties: list[Party]
    # One line: "Ready", "Blocked: fiscal certificate missing", "Waiting on seller, 3 days overdue", "Draft ready".
    reason: str


class Case(CaseSummary):
    contract_type: ContractType
    property_type: PropertyType
    notary_id: int
    # Per party: {"seller": {"married": true}, "buyer": {...}, "property": {"mortgage": false}}.
    facts: dict[str, Any]


class NeedsYou(Schema):
    """One thing that waits on the notary."""

    kind: Literal["booking", "fields_to_confirm", "legal_question", "draft_to_approve"]
    ref_id: int
    case_id: int | None
    title: str
    appointment_at: datetime | None
    # Arrived outside working hours: shown marked, and the client was told when the notary will see it.
    outside_hours: bool


class AgentSummary(Schema):
    since: datetime
    documents_read: int
    conflicts_found: int
    requests_sent: int


class Dashboard(Schema):
    needs_you: list[NeedsYou]
    upcoming: list[CaseSummary]
    agents: AgentSummary


class Slot(Schema):
    start: datetime
    end: datetime


class BookingCreate(Schema):
    party_role: PartyRole
    property_type: PropertyType
    slot_start: datetime
    answers: dict[str, bool | str]


class Booking(BookingCreate):
    id: int
    requested_by_id: int
    contract_type: ContractType
    status: BookingStatus
    case_id: int | None
    created_at: datetime


class Invite(Schema):
    """A link the client assistant gives its client to pass to the other party."""

    party_role: PartyRole
    url: str
    expires_at: datetime


class PartyFacts(Schema):
    """A party's own answers (married, divorced, ...); the property's (mortgage, ...) come from the seller."""

    facts: dict[str, bool | str]
