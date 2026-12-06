"""Booking a slot, the notary accepting it into a case, inviting the other party, and each party's facts."""

import re
from datetime import UTC, date, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CaseFile
from app.models.enums import Actor, CaseStatus, ContractType, PropertyType
from app.policy import PermissionDenied
from app.seed import seed
from app.services import bookings
from tests.conftest import user

MONDAY, SUNDAY = date(2030, 1, 7), date(2030, 1, 13)  # winter: Romania is UTC+2


@pytest.fixture
async def seeded(db: AsyncSession) -> None:
    await seed(db)


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def slots(api: AsyncClient, start: date = MONDAY, end: date = SUNDAY) -> list[str]:
    response = await api.get("/api/slots", params={"start": start.isoformat(), "end": end.isoformat()})
    assert response.status_code == 200, response.text
    return [s["start"] for s in response.json()]


def booking(slot: str, **answers: bool | str) -> dict:
    return {"party_role": "seller", "property_type": "apartment", "slot_start": slot, "answers": answers}


@pytest.mark.usefixtures("seeded")
async def test_slots_are_working_hours_romanian_time_and_skip_taken_ones(api: AsyncClient, db: AsyncSession) -> None:
    await login(api, "seller")
    week = await slots(api)
    assert len(week) == 5 * 8  # Mon-Fri, 9:00 to 16:00 starts; no weekend
    assert week[0] == "2030-01-07T07:00:00Z" and week[7] == "2030-01-07T14:00:00Z"
    assert (await slots(api, date(2030, 7, 1), date(2030, 7, 1)))[0] == "2030-07-01T06:00:00Z"  # summer time
    assert await slots(api, date(2030, 1, 12), SUNDAY) == []

    assert (await api.post("/api/bookings", json=booking(week[1]))).status_code == 201
    notary = await user(db, "notary")
    db.add(
        CaseFile(
            number="TEST-SLOT",
            contract_type=ContractType.APARTMENT_SALE,
            property_type=PropertyType.APARTMENT,
            appointment_at=datetime(2030, 1, 8, 8, 30, tzinfo=UTC),  # overlaps 8:00 and 9:00 UTC
            notary_id=notary.id,
        )
    )
    db.add(
        CaseFile(
            number="TEST-CANCELLED",
            contract_type=ContractType.APARTMENT_SALE,
            property_type=PropertyType.APARTMENT,
            status=CaseStatus.CANCELLED,
            appointment_at=datetime(2030, 1, 9, 7, tzinfo=UTC),
            notary_id=notary.id,
        )
    )
    await db.commit()
    left = await slots(api)
    assert len(left) == 40 - 3
    assert week[1] not in left and "2030-01-08T08:00:00Z" not in left and "2030-01-08T09:00:00Z" not in left
    assert "2030-01-09T07:00:00Z" in left  # a cancelled case frees its slot

    assert (await api.get("/api/slots", params={"start": "2030-01-13", "end": "2030-01-07"})).status_code == 400
    assert (await api.get("/api/slots", params={"start": "2030-01-01", "end": "2030-02-15"})).status_code == 400


@pytest.mark.usefixtures("seeded")
async def test_accepting_a_booking_creates_the_case_with_facts_and_the_party(
    api: AsyncClient, db: AsyncSession
) -> None:
    await login(api, "seller")
    earlier = [b["id"] for b in (await api.get("/api/bookings")).json()]  # the dev database may hold demo bookings
    slot = (await slots(api))[2]
    sent = await api.post("/api/bookings", json=booking(slot, married=True, mortgage=False, note="ground floor"))
    assert sent.status_code == 201 and sent.json()["status"] == "pending"
    assert (await api.post("/api/bookings", json=booking(slot))).status_code == 409  # taken now
    assert (await api.post("/api/bookings", json=booking("2030-01-12T08:00:00Z"))).status_code == 409  # Saturday
    booking_id = sent.json()["id"]
    assert [b["id"] for b in (await api.get("/api/bookings")).json() if b["id"] not in earlier] == [booking_id]
    assert (await api.post(f"/api/bookings/{booking_id}/accept")).status_code == 403
    seller = await user(db, "seller")
    with pytest.raises(PermissionDenied):
        await bookings.accept_booking(db, actor=Actor.CLIENT_ASSISTANT, user=seller, booking_id=booking_id)

    await login(api, "notary")
    assert booking_id in [b["id"] for b in (await api.get("/api/bookings")).json()]
    accepted = await api.post(f"/api/bookings/{booking_id}/accept")
    assert accepted.status_code == 200, accepted.text
    case = accepted.json()
    assert re.fullmatch(r"NTR-\d{4}-\d{3}", case["number"])
    assert case["appointment_at"] == slot
    assert case["facts"] == {"seller": {"married": True}, "property": {"mortgage": False}}
    assert [(p["user_id"], p["party_role"]) for p in case["parties"]] == [(seller.id, "seller")]
    assert (await api.post(f"/api/bookings/{booking_id}/accept")).status_code == 409
    assert booking_id not in [b["id"] for b in (await api.get("/api/bookings")).json()]
    assert slot not in await slots(api)  # the case holds the slot now

    await login(api, "seller")
    [mine] = [b for b in (await api.get("/api/bookings")).json() if b["id"] not in earlier]
    assert mine["status"] == "accepted" and mine["case_id"] == case["id"]
    assert case["id"] in [c["id"] for c in (await api.get("/api/cases")).json()]


@pytest.mark.usefixtures("seeded")
async def test_declining_frees_the_slot(api: AsyncClient) -> None:
    await login(api, "buyer")
    slot = (await slots(api))[3]
    sent = await api.post("/api/bookings", json={**booking(slot), "party_role": "buyer"})
    booking_id = sent.json()["id"]
    assert (await api.post(f"/api/bookings/{booking_id}/decline")).status_code == 403

    await login(api, "notary")
    declined = await api.post(f"/api/bookings/{booking_id}/decline")
    assert declined.status_code == 200 and declined.json()["status"] == "declined"
    assert (await api.post(f"/api/bookings/{booking_id}/accept")).status_code == 409
    assert slot in await slots(api)


async def accepted_case(api: AsyncClient, answers: dict | None = None) -> dict:
    await login(api, "seller")
    slot = (await slots(api))[4]
    booking_id = (await api.post("/api/bookings", json=booking(slot, **(answers or {})))).json()["id"]
    await login(api, "notary")
    return (await api.post(f"/api/bookings/{booking_id}/accept")).json()


@pytest.mark.usefixtures("seeded")
async def test_an_invite_brings_in_the_other_party(api: AsyncClient, db: AsyncSession) -> None:
    case = await accepted_case(api)
    assert (await api.post(f"/api/cases/{case['id']}/invite")).status_code == 403  # the notary isn't a party

    await login(api, "seller")
    invite = await api.post(f"/api/cases/{case['id']}/invite")
    assert invite.status_code == 201 and invite.json()["party_role"] == "buyer"
    token = invite.json()["url"].removeprefix("/invite/")
    assert (await api.post(f"/api/invites/{token}/accept")).status_code == 403  # for the buyer, not the seller

    await login(api, "buyer")
    assert (await api.post("/api/invites/not-a-token/accept")).status_code == 400
    assert (await api.post(f"/api/invites/{token}x/accept")).status_code == 400
    joined = await api.post(f"/api/invites/{token}/accept")
    assert joined.status_code == 200, joined.text
    buyer = await user(db, "buyer")
    assert (buyer.id, "buyer") in [(p["user_id"], p["party_role"]) for p in joined.json()["parties"]]
    assert (await api.post(f"/api/invites/{token}/accept")).status_code == 409

    await login(api, "seller")
    assert (await api.post(f"/api/cases/{case['id']}/invite")).status_code == 409  # the case has a buyer


@pytest.mark.usefixtures("seeded")
async def test_a_married_seller_brings_the_spouse_rows_onto_the_checklist(api: AsyncClient) -> None:
    case = await accepted_case(api, {"married": False})
    url = f"/api/cases/{case['id']}/checklist"
    assert not [r for r in (await api.get(url)).json() if r["from_party"] == "seller_spouse"]

    facts = f"/api/cases/{case['id']}/parties/me/facts"
    assert (await api.put(facts, json={"facts": {"married": True}})).status_code == 403  # the notary has no facts
    await login(api, "seller")
    answers = {"married": True, "divorced": False, "acquired_during_marriage": True}
    updated = await api.put(facts, json={"facts": answers})
    assert updated.status_code == 200, updated.text
    assert updated.json()["facts"] == {
        "seller": {"married": True, "divorced": False},
        "property": {"acquired_during_marriage": True},
    }

    await login(api, "notary")
    spouse_rows = [r for r in (await api.get(url)).json() if r["from_party"] == "seller_spouse"]
    assert spouse_rows and {r["doc_type"] for r in spouse_rows} >= {"id_card", "spouse_consent"}


@pytest.mark.usefixtures("seeded")
async def test_only_the_seller_answers_about_the_apartment(api: AsyncClient) -> None:
    case = await accepted_case(api)
    await login(api, "seller")
    token = (await api.post(f"/api/cases/{case['id']}/invite")).json()["url"].removeprefix("/invite/")
    await login(api, "buyer")
    assert (await api.post(f"/api/invites/{token}/accept")).status_code == 200

    facts = f"/api/cases/{case['id']}/parties/me/facts"
    assert (await api.put(facts, json={"facts": {"mortgage": True}})).status_code == 400
    updated = await api.put(facts, json={"facts": {"married": False}})
    assert updated.status_code == 200 and updated.json()["facts"]["buyer"] == {"married": False}
