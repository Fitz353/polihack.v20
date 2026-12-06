"""Cases, checklist, documents and the notary's dashboard: who sees what, and what the one-line reason says."""

from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentAction, AppUser, BookingRequest, CaseFile, CaseParty, Draft
from app.models.enums import (
    Actor,
    Approval,
    ContractType,
    DocParty,
    DocType,
    PartyRole,
    PropertyType,
    Role,
)
from app.services import checks
from tests.conftest import add_doc, user


async def with_seller(db: AsyncSession, case: CaseFile) -> None:
    db.add(CaseParty(case_id=case.id, user_id=(await user(db, "seller")).id, party_role=PartyRole.SELLER))
    await db.commit()


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_who_sees_a_case(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await with_seller(db, case)
    assert (await api.get("/api/cases")).status_code == 401

    await login(api, "notary")
    assert case.id in [c["id"] for c in (await api.get("/api/cases")).json()]
    body = (await api.get(f"/api/cases/{case.id}")).json()
    assert body["number"] == "TEST-1" and body["facts"]["seller"]["married"] is False
    assert body["reason"] == "Not checked yet"

    await login(api, "seller")
    assert case.id in [c["id"] for c in (await api.get("/api/cases")).json()]
    assert [p["party_role"] for p in (await api.get(f"/api/cases/{case.id}")).json()["parties"]] == ["seller"]

    await login(api, "buyer")  # not a party to this case
    assert case.id not in [c["id"] for c in (await api.get("/api/cases")).json()]
    assert (await api.get(f"/api/cases/{case.id}")).status_code == 404


async def test_another_notary_does_not_see_the_case(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    db.add(AppUser(username="notary-b", display_name="Other notary", role=Role.NOTARY))
    await db.commit()
    await login(api, "notary-b")
    assert (await api.get(f"/api/cases/{case.id}")).status_code == 404
    assert (await api.get(f"/api/cases/{case.id}/checklist")).status_code == 404
    assert (await api.get(f"/api/cases/{case.id}/documents")).status_code == 404


async def test_checklist_follows_the_facts_and_the_uploads(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await with_seller(db, case)
    # Expires before the appointment (2026-12-07).
    card = await add_doc(db, case, DocType.ID_CARD, DocParty.SELLER, document__expiry_date="2026-12-01")
    await add_doc(db, case, DocType.ID_CARD, DocParty.BUYER, document__expiry_date="2030-01-01")

    await login(api, "notary")
    rows = (await api.get(f"/api/cases/{case.id}/checklist")).json()
    by_key = {(r["doc_type"], r["from_party"]): r for r in rows}
    assert (by_key[("id_card", "seller")]["status"], by_key[("id_card", "seller")]["document_id"]) == (
        "expired",
        card.id,
    )
    assert by_key[("id_card", "buyer")]["status"] == "uploaded"
    assert by_key[("property_title", "seller")]["status"] == "missing"
    assert not any(r["from_party"] == "seller_spouse" for r in rows)  # the seller isn't married
    assert any(r["from_party"] == "office" for r in rows)

    await login(api, "seller")
    seller_rows = (await api.get(f"/api/cases/{case.id}/checklist")).json()
    assert seller_rows and {r["from_party"] for r in seller_rows} <= {"seller", "seller_spouse"}
    docs = (await api.get(f"/api/cases/{case.id}/documents")).json()
    assert [(d["doc_type"], d["party"]) for d in docs] == [("id_card", "seller")]


async def test_a_married_seller_brings_the_spouse_documents(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    case.facts = {**case.facts, "seller": {"married": True, "divorced": False}}
    await db.commit()
    await login(api, "notary")
    rows = (await api.get(f"/api/cases/{case.id}/checklist")).json()
    assert any(r["from_party"] == "seller_spouse" for r in rows)


async def test_the_reason_comes_from_the_check_results(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    notary = await user(db, "notary")
    await checks.run_checks(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    await login(api, "notary")
    reason = (await api.get(f"/api/cases/{case.id}")).json()["reason"]
    assert reason.startswith("Blocked: ") and reason.endswith(" missing")


async def test_dashboard(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    notary, seller = await user(db, "notary"), await user(db, "seller")
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    db.add_all(
        [
            BookingRequest(
                requested_by_id=seller.id,
                party_role=PartyRole.SELLER,
                contract_type=ContractType.APARTMENT_SALE,
                property_type=PropertyType.APARTMENT,
                slot_start=datetime(2026, 12, 9, 10, tzinfo=UTC),
                answers={},
            ),
            Draft(case_id=case.id, version=1, storage_path="drafts/1.docx"),
            AgentAction(
                actor=Actor.OFFICE_AGENT,
                on_behalf_of_user_id=notary.id,
                case_id=case.id,
                tool="read_document",
                args={"document_id": title.id},
                approval=Approval.NOT_NEEDED,
            ),
        ]
    )
    await db.commit()

    await login(api, "seller")
    assert (await api.get("/api/dashboard")).status_code == 403

    await login(api, "notary")
    body = (await api.get("/api/dashboard")).json()
    kinds = {(n["kind"], n["case_id"]) for n in body["needs_you"]}
    assert ("booking", None) in kinds and ("draft_to_approve", case.id) in kinds
    assert all(isinstance(n["outside_hours"], bool) for n in body["needs_you"])
    assert body["agents"]["documents_read"] >= 1
    assert all(u["status"] == "open" for u in body["upcoming"])
