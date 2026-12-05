"""The messages the office agent (backend) and the client assistants (agent2) exchange over A2A.

Each message travels as an A2A DataPart (JSON). The contract is contracts/a2a.schema.json at the repo root.
This file exists twice, as backend/app/a2a_messages.py and agent2/app/a2a_messages.py, byte for byte the same:
change both, then regenerate the schema (cd agent2 && UPDATE_CONTRACTS=1 uv run pytest).
"""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import BaseModel, Field, TypeAdapter, model_validator

# The same values as the backend's enums (backend/app/models/enums.py).
DocType = Literal[
    "id_card",
    "property_title",
    "land_registry_extract",
    "fiscal_certificate",
    "energy_certificate",
    "marriage_certificate",
    "owners_association_certificate",
    "utility_bill",
    "spouse_consent",
    "bank_consent",
]
DocParty = Literal["seller", "buyer", "seller_spouse", "buyer_spouse", "office"]
PartyRole = Literal["seller", "buyer"]
PropertyType = Literal["apartment", "house"]


class Envelope(BaseModel):
    message_id: str = Field(default_factory=lambda: uuid4().hex)
    # The message_id this one answers: an answer arrives later, as a new A2A task, and must find its request.
    in_reply_to: str | None = None
    sent_at: datetime


class BookingRequest(Envelope):
    """Client assistant -> office agent: the client asks for an appointment."""

    type: Literal["booking_request"] = "booking_request"
    party_role: PartyRole
    contract_type: Literal["apartment_sale"] = "apartment_sale"
    property_type: PropertyType
    slot_start: datetime
    # The assistant's questions and the client's answers: married, divorced, mortgage, ...
    answers: dict[str, bool | str]


class BookingAnswer(Envelope):
    """Office agent -> client assistant: the notary accepted or declined. The notary decides, never an agent."""

    type: Literal["booking_answer"] = "booking_answer"
    booking_id: int
    accepted: bool
    case_id: int | None = None
    reason: str | None = None


class DocumentRequest(Envelope):
    """Office agent -> client assistant: a missing, unclear or expired document."""

    type: Literal["document_request"] = "document_request"
    case_id: int
    request_id: int
    doc_type: DocType
    party: DocParty
    reason: str
    due_at: datetime | None = None


class DocumentAnswer(Envelope):
    """Client assistant -> office agent: the client uploaded the document (it is already stored by the API)."""

    type: Literal["document_answer"] = "document_answer"
    case_id: int
    request_id: int
    document_id: int


class ClarificationRequest(Envelope):
    """Office agent -> client assistant: a question for the client."""

    type: Literal["clarification_request"] = "clarification_request"
    case_id: int
    request_id: int
    question: str


class ClarificationAnswer(Envelope):
    """Client assistant -> office agent.

    The assistant may answer facts from existing uploads on its own; a new statement needs the client's OK
    (product.md 2). Code fills these fields, never the model: a fact cites the uploads it came from, and a new
    statement carries the id of the confirmation the client approved in agent 2 (its require_confirmation call).
    """

    type: Literal["clarification_answer"] = "clarification_answer"
    case_id: int
    request_id: int
    answer: str
    source_document_ids: list[int] = []
    client_confirmation_id: str | None = None

    @model_validator(mode="after")
    def _backed_by_an_upload_or_the_client(self) -> Self:
        if not self.source_document_ids and self.client_confirmation_id is None:
            raise ValueError("an answer cites source_document_ids or carries the client's client_confirmation_id")
        return self


class StatusUpdate(Envelope):
    """Office agent -> client assistant: what changed, to tell the client. Before the notary accepts a booking
    there is no case yet, so it names the booking instead."""

    type: Literal["status_update"] = "status_update"
    case_id: int | None = None
    booking_id: int | None = None
    summary: str
    # When the notary will see it, if the step waits on the notary outside working hours.
    notary_sees_it_at: datetime | None = None


A2AMessage = Annotated[
    BookingRequest
    | BookingAnswer
    | DocumentRequest
    | DocumentAnswer
    | ClarificationRequest
    | ClarificationAnswer
    | StatusUpdate,
    Field(discriminator="type"),
]
a2a_message = TypeAdapter[A2AMessage](A2AMessage)
