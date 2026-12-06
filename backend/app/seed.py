"""Seed data every environment needs: the demo users, the checklist and the demo case. Safe to run again.

Run: uv run python -m app.seed (after uv run alembic upgrade head).
Before a demo or a rehearsal: uv run python -m app.seed --reset-demo deletes the demo case with everything in it
(documents, checks, drafts) and creates it again, with the appointment tomorrow at 10:00.
"""

import argparse
import asyncio
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal, engine
from app.models import AppUser, CaseFile, CaseParty, DocumentRequirement
from app.models.enums import (
    Condition,
    ContractType,
    DocParty,
    DocType,
    PartyRole,
    Phase,
    PropertyType,
    Role,
    ValidityKind,
)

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


# product.md 7: one apartment, a married seller, one buyer. The flat was bought during the seller's marriage, so the
# checklist asks for the spouse's ID and consent, and the notary gets the spouse-consent question. No documents:
# they arrive through the real upload, so the office agent reads every one of them (rule 6).
DEMO_CASE_NUMBER = "NTR-2026-001"
DEMO_FACTS: dict[str, Any] = {
    "seller": {"married": True, "divorced": False},
    "buyer": {"married": False, "divorced": False},
    "property": {"acquired_during_marriage": True, "mortgage": False},
}


def demo_appointment(today: date) -> datetime:
    """Tomorrow at 10:00, in the time zone of the machine that runs the seed (the demo laptop's)."""
    return datetime.combine(today + timedelta(days=1), time(10)).astimezone()


async def seed_demo_case(session: AsyncSession, today: date) -> None:
    """Creates the demo case unless it exists; an existing one keeps its appointment and its documents."""
    if await session.scalar(select(CaseFile.id).where(CaseFile.number == DEMO_CASE_NUMBER)) is not None:
        return
    users = {user.username: user for user in await session.scalars(select(AppUser))}
    session.add(
        CaseFile(
            number=DEMO_CASE_NUMBER,
            contract_type=ContractType.APARTMENT_SALE,
            property_type=PropertyType.APARTMENT,
            appointment_at=demo_appointment(today),
            notary_id=users["notary"].id,
            facts=DEMO_FACTS,
            parties=[
                CaseParty(user_id=users["seller"].id, party_role=PartyRole.SELLER),
                CaseParty(user_id=users["buyer"].id, party_role=PartyRole.BUYER),
            ],
        )
    )
    await session.flush()


async def reset_demo_case(session: AsyncSession, today: date) -> None:
    """Deletes the demo case (its documents, checks and drafts go with it) and creates it again."""
    await session.execute(delete(CaseFile).where(CaseFile.number == DEMO_CASE_NUMBER))
    await seed_demo_case(session, today)


async def seed(session: AsyncSession, today: date | None = None) -> None:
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
    await seed_demo_case(session, today or date.today())


async def main(reset_demo: bool) -> None:
    async with SessionLocal() as session:
        await seed(session)
        if reset_demo:
            await reset_demo_case(session, date.today())
        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the demo users, the checklist and the demo case.")
    parser.add_argument(
        "--reset-demo", action="store_true", help="recreate the demo case, appointment tomorrow at 10:00"
    )
    asyncio.run(main(parser.parse_args().reset_demo))
