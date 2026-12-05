"""What the checks read and return. Plain frozen data, so the rules are pure and easy to test."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.models.enums import CheckKey, CheckStatus, Condition, DocParty, DocType, Phase, PropertyType, ValidityKind


@dataclass(frozen=True, slots=True)
class RequirementView:
    """A checklist row (`DocumentRequirement`) of the case's contract type."""

    doc_type: DocType
    from_party: DocParty
    condition: Condition
    validity_kind: ValidityKind
    validity_amount: int | None
    phase: Phase


@dataclass(frozen=True, slots=True)
class DocView:
    """The current version of one uploaded document and the fields read from it."""

    id: int
    doc_type: DocType
    party: DocParty
    fields: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CaseSnapshot:
    property_type: PropertyType
    facts: Mapping[str, Any]  # CaseFile.facts: {"seller": {...}, "buyer": {...}, "property": {...}}
    appointment_on: date | None
    requirements: tuple[RequirementView, ...]
    documents: tuple[DocView, ...]  # current versions only

    def document(self, doc_type: DocType, party: DocParty) -> DocView | None:
        return next((d for d in self.documents if d.doc_type == doc_type and d.party == party), None)


@dataclass(frozen=True, slots=True)
class Finding:
    check_key: CheckKey
    status: CheckStatus
    details: dict[str, Any]  # JSON: what was compared or what is missing, for the notary and the agent
    document_ids: tuple[int, ...]  # the document versions this result read
