"""SQLAlchemy models. Import every model module here so Alembic autogenerate sees it.

Relationships use lazy="raise": load related rows explicitly (selectinload), never by accident in async code.
Table names never reuse ADK's (sessions, events, app_states, user_states) or A2A's (tasks): see base.is_ours.
"""

from app.models.audit import AgentAction
from app.models.base import Base
from app.models.case import AppUser, BookingRequest, CaseFile, CaseParty
from app.models.document import Document, DocumentRequirement, ExtractedField
from app.models.review import (
    CaseField,
    CheckResult,
    DocRequest,
    Draft,
    LegalQuestion,
    case_field_source,
    check_result_document,
)

__all__ = [
    "AgentAction",
    "AppUser",
    "Base",
    "BookingRequest",
    "CaseField",
    "CaseFile",
    "CaseParty",
    "CheckResult",
    "DocRequest",
    "Document",
    "DocumentRequirement",
    "Draft",
    "ExtractedField",
    "LegalQuestion",
    "case_field_source",
    "check_result_document",
]
