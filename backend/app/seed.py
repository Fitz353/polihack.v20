"""Seed data every environment needs: the demo users and the checklist. Safe to run again.

Run: uv run python -m app.seed (after uv run alembic upgrade head). The demo case is added in Phase 1.
"""

import asyncio

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal, engine
from app.models import AppUser, DocumentRequirement
from app.models.enums import Condition, ContractType, DocParty, DocType, Phase, Role, ValidityKind

# Invented names (product.md 7: demo data has no real people).
USERS = [
    {"username": "notary", "display_name": "Elena Marinescu", "role": Role.NOTARY},
    {"username": "seller", "display_name": "Andrei Popa", "role": Role.SELLER},
    {"username": "buyer", "display_name": "Maria Dumitru", "role": Role.BUYER},
]

S, B, SS, BS, OFFICE = DocParty.SELLER, DocParty.BUYER, DocParty.SELLER_SPOUSE, DocParty.BUYER_SPOUSE, DocParty.OFFICE
MUST, LATER = Phase.MUST_HAVE, Phase.LATER

# product.md 4, apartment sale: (document, from whom, when, validity, amount, phase).
APARTMENT_SALE = [
    (DocType.ID_CARD, S, Condition.ALWAYS, ValidityKind.EXPIRY_DATE, None, MUST),
    (DocType.ID_CARD, B, Condition.ALWAYS, ValidityKind.EXPIRY_DATE, None, MUST),
    (DocType.ID_CARD, SS, Condition.MARRIED, ValidityKind.EXPIRY_DATE, None, MUST),
    (DocType.ID_CARD, BS, Condition.MARRIED, ValidityKind.EXPIRY_DATE, None, MUST),
    (DocType.PROPERTY_TITLE, S, Condition.ALWAYS, ValidityKind.NONE, None, MUST),
    (DocType.LAND_REGISTRY_EXTRACT, OFFICE, Condition.ALWAYS, ValidityKind.WORKING_DAYS, 10, MUST),
    (DocType.FISCAL_CERTIFICATE, OFFICE, Condition.ALWAYS, ValidityKind.NONE, None, MUST),
    (DocType.ENERGY_CERTIFICATE, S, Condition.ALWAYS, ValidityKind.YEARS, 10, MUST),
    (DocType.MARRIAGE_CERTIFICATE, S, Condition.MARRIED_OR_DIVORCED, ValidityKind.NONE, None, MUST),
    (DocType.MARRIAGE_CERTIFICATE, B, Condition.MARRIED_OR_DIVORCED, ValidityKind.NONE, None, MUST),
    (DocType.OWNERS_ASSOCIATION_CERTIFICATE, S, Condition.APARTMENT, ValidityKind.DAYS, 30, LATER),
    (DocType.UTILITY_BILL, S, Condition.APARTMENT, ValidityKind.MONTHS, 2, LATER),
    (DocType.SPOUSE_CONSENT, SS, Condition.ACQUIRED_DURING_MARRIAGE, ValidityKind.NONE, None, LATER),
    (DocType.BANK_CONSENT, S, Condition.MORTGAGE, ValidityKind.NONE, None, LATER),
]


async def seed(session: AsyncSession) -> None:
    """Inserts missing rows; existing ones are left as they are."""
    await session.execute(insert(AppUser).values(USERS).on_conflict_do_nothing(index_elements=["username"]))
    requirements = [
        {
            "contract_type": ContractType.APARTMENT_SALE,
            "doc_type": doc_type,
            "from_party": party,
            "condition": condition,
            "validity_kind": validity_kind,
            "validity_amount": amount,
            "phase": phase,
        }
        for doc_type, party, condition, validity_kind, amount, phase in APARTMENT_SALE
    ]
    await session.execute(insert(DocumentRequirement).values(requirements).on_conflict_do_nothing())


async def main() -> None:
    async with SessionLocal() as session:
        await seed(session)
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
