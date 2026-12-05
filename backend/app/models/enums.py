"""Every fixed set of values the database stores. API schemas and the permission policy reuse them."""

from enum import StrEnum


class Role(StrEnum):
    """A human user's role. A human office assistant may be added later (product.md 2)."""

    NOTARY = "notary"
    SELLER = "seller"
    BUYER = "buyer"


class Actor(StrEnum):
    """Who did something: a human role or an agent (TEAM_PLAN 3.3 rule 3)."""

    NOTARY = "notary"
    SELLER = "seller"
    BUYER = "buyer"
    OFFICE_AGENT = "office_agent"
    CLIENT_ASSISTANT = "client_assistant"
    MCP_AGENT = "mcp_agent"


class ContractType(StrEnum):
    APARTMENT_SALE = "apartment_sale"


class PropertyType(StrEnum):
    APARTMENT = "apartment"
    HOUSE = "house"


class CaseStatus(StrEnum):
    OPEN = "open"
    APPROVED = "approved"
    CANCELLED = "cancelled"


class PartyRole(StrEnum):
    SELLER = "seller"
    BUYER = "buyer"


class DocParty(StrEnum):
    """Whose document it is. Spouses are people in the case, not users."""

    SELLER = "seller"
    BUYER = "buyer"
    SELLER_SPOUSE = "seller_spouse"
    BUYER_SPOUSE = "buyer_spouse"
    OFFICE = "office"


class DocType(StrEnum):
    ID_CARD = "id_card"
    PROPERTY_TITLE = "property_title"
    LAND_REGISTRY_EXTRACT = "land_registry_extract"
    FISCAL_CERTIFICATE = "fiscal_certificate"
    ENERGY_CERTIFICATE = "energy_certificate"
    MARRIAGE_CERTIFICATE = "marriage_certificate"
    OWNERS_ASSOCIATION_CERTIFICATE = "owners_association_certificate"
    UTILITY_BILL = "utility_bill"
    SPOUSE_CONSENT = "spouse_consent"
    BANK_CONSENT = "bank_consent"


class Condition(StrEnum):
    """When a checklist row applies, read from the case facts."""

    ALWAYS = "always"
    MARRIED = "married"
    MARRIED_OR_DIVORCED = "married_or_divorced"
    APARTMENT = "apartment"
    ACQUIRED_DURING_MARRIAGE = "acquired_during_marriage"
    MORTGAGE = "mortgage"


class ValidityKind(StrEnum):
    NONE = "none"
    EXPIRY_DATE = "expiry_date"  # the document's own expiry date field
    WORKING_DAYS = "working_days"
    DAYS = "days"
    MONTHS = "months"
    YEARS = "years"


class Phase(StrEnum):
    MUST_HAVE = "must_have"
    LATER = "later"


class BookingStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class FieldStatus(StrEnum):
    UNCONFIRMED = "unconfirmed"
    CONFIRMED = "confirmed"
    OUT_OF_DATE = "out_of_date"


class CheckKey(StrEnum):
    COMPLETENESS = "completeness"
    OWNER_MATCH = "owner_match"
    AREA_MATCH = "area_match"
    CADASTRAL_MATCH = "cadastral_match"
    EXPIRY = "expiry"
    MARRIAGE = "marriage"
    MORTGAGE = "mortgage"


class CheckStatus(StrEnum):
    PASSED = "passed"
    MISSING = "missing"
    CONFLICT = "conflict"
    NEEDS_REVIEW = "needs_review"
    OUT_OF_DATE = "out_of_date"


class RequestKind(StrEnum):
    DOCUMENT = "document"
    CLARIFICATION = "clarification"


class RequestStatus(StrEnum):
    OPEN = "open"
    ANSWERED = "answered"
    CANCELLED = "cancelled"


class LegalQuestionKind(StrEnum):
    SPOUSE_CONSENT = "spouse_consent"
    MORTGAGE = "mortgage"


class LegalQuestionStatus(StrEnum):
    OPEN = "open"
    DECIDED = "decided"


class DraftStatus(StrEnum):
    GENERATED = "generated"
    APPROVED = "approved"
    SENT_BACK = "sent_back"
    OUT_OF_DATE = "out_of_date"


class Approval(StrEnum):
    NOT_NEEDED = "not_needed"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
