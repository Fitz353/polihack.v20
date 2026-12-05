"""The demo case (product.md 7): one apartment, a married seller, one buyer, appointment tomorrow."""

from datetime import date, datetime, time

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import AppUser, CaseFile, Document
from app.models.enums import ContractType, DocParty, DocType, PartyRole, PropertyType
from app.seed import DEMO_CASE_NUMBER, reset_demo_case, seed

DAY_ONE, DAY_TWO = date(2026, 12, 7), date(2026, 12, 9)


@pytest.fixture(autouse=True)
async def no_demo_case_yet(db: AsyncSession) -> None:
    """Each test starts without the demo case, even on a dev database that has one (rolled back after the test)."""
    await db.execute(delete(CaseFile).where(CaseFile.number == DEMO_CASE_NUMBER))


async def demo_case(db: AsyncSession) -> CaseFile:
    db.expunge_all()  # read what is in the database, not objects cached by the seed
    query = select(CaseFile).where(CaseFile.number == DEMO_CASE_NUMBER).options(selectinload(CaseFile.parties))
    return (await db.scalars(query)).one()


def local(at: datetime) -> datetime:
    return at.astimezone()


async def test_the_demo_case_is_an_apartment_sale_with_a_married_seller_and_a_buyer(db: AsyncSession) -> None:
    await seed(db, DAY_ONE)

    case = await demo_case(db)
    users = {user.id: user.username for user in await db.scalars(select(AppUser))}

    assert (case.contract_type, case.property_type) == (ContractType.APARTMENT_SALE, PropertyType.APARTMENT)
    assert users[case.notary_id] == "notary"
    assert {(users[party.user_id], party.party_role) for party in case.parties} == {
        ("seller", PartyRole.SELLER),
        ("buyer", PartyRole.BUYER),
    }
    assert case.facts["seller"]["married"] is True
    assert case.facts["buyer"]["married"] is False
    assert case.facts["property"] == {"acquired_during_marriage": True, "mortgage": False}


async def test_the_appointment_is_tomorrow_at_ten_local_time(db: AsyncSession) -> None:
    await seed(db, DAY_ONE)

    appointment = (await demo_case(db)).appointment_at

    assert appointment is not None
    assert (local(appointment).date(), local(appointment).time()) == (date(2026, 12, 8), time(10))


async def test_the_demo_case_starts_without_documents(db: AsyncSession) -> None:
    await seed(db, DAY_ONE)

    case = await demo_case(db)

    assert await db.scalar(select(func.count()).select_from(Document).where(Document.case_id == case.id)) == 0


async def test_seeding_again_keeps_the_existing_demo_case(db: AsyncSession) -> None:
    await seed(db, DAY_ONE)
    first = await demo_case(db)

    await seed(db, DAY_TWO)
    again = await demo_case(db)

    assert again.id == first.id
    assert again.appointment_at == first.appointment_at


async def test_reset_recreates_the_demo_case_empty_with_a_new_appointment(db: AsyncSession) -> None:
    await seed(db, DAY_ONE)
    old = await demo_case(db)
    db.add(
        Document(
            case_id=old.id,
            doc_type=DocType.ID_CARD,
            party=DocParty.SELLER,
            uploaded_by_id=old.notary_id,
            filename="id.pdf",
            storage_path="uploads/id.pdf",
            mime_type="application/pdf",
            size_bytes=1,
        )
    )
    await db.flush()

    await reset_demo_case(db, DAY_TWO)
    new = await demo_case(db)

    assert new.id != old.id
    assert new.appointment_at is not None
    assert local(new.appointment_at).date() == date(2026, 12, 10)
    assert await db.scalar(select(func.count()).select_from(Document).where(Document.case_id == old.id)) == 0
    assert len(new.parties) == 2
