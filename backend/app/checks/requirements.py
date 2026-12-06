"""Which checklist rows apply to a case. Shared by the completeness check and the checklist endpoint."""

from collections.abc import Mapping
from typing import Any

from app.checks.inputs import RequirementView
from app.models.enums import Condition, DocParty, PropertyType

# A spouse's rows depend on their principal's answers ("married seller → seller's spouse brings an ID").
PRINCIPAL = {
    DocParty.SELLER: "seller",
    DocParty.BUYER: "buyer",
    DocParty.SELLER_SPOUSE: "seller",
    DocParty.BUYER_SPOUSE: "buyer",
}


def answer(facts: Mapping[str, Any], group: str | None, key: str) -> bool | None:
    """One yes/no answer from CaseFile.facts: True, False, or None when nobody answered (never guessed)."""
    answers = facts.get(group) if group else None
    value = answers.get(key) if isinstance(answers, Mapping) else None
    return value if isinstance(value, bool) else None


def applies(requirement: RequirementView, facts: Mapping[str, Any], property_type: PropertyType) -> bool | None:
    """True or False, or None when it depends on a question nobody answered yet."""
    party = PRINCIPAL.get(requirement.from_party)
    match requirement.condition:
        case Condition.ALWAYS:
            return True
        case Condition.MARRIED:
            return answer(facts, party, "married")
        case Condition.MARRIED_OR_DIVORCED:
            married, divorced = answer(facts, party, "married"), answer(facts, party, "divorced")
            if married or divorced:
                return True
            return False if married is False and divorced is False else None
        case Condition.APARTMENT:
            return property_type == PropertyType.APARTMENT
        case Condition.ACQUIRED_DURING_MARRIAGE:
            return answer(facts, "property", "acquired_during_marriage")
        case Condition.MORTGAGE:
            return answer(facts, "property", "mortgage")
        case _:
            raise ValueError(f"Unknown checklist condition: {requirement.condition}")
