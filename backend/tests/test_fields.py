"""Case fields: built from what was read, confirmed only by the notary, and a late document version marks only
what read the old version out of date (product.md 3, steps 6 and 9)."""

from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks import fields as f
from app.models import CaseFile, CheckResult, Draft, ExtractedField
from app.models.enums import Actor, CheckKey, CheckStatus, DocParty, DocType, DraftStatus
from app.policy import PermissionDenied
from app.services import checks, documents, fields
from tests.conftest import add_doc, user


async def read_case(db: AsyncSession, case: CaseFile) -> None:
    """The documents of a clean case, as the office agent would have read them."""
    await add_doc(db, case, DocType.ID_CARD, DocParty.SELLER, holder__full_name="Andrei Popa")
    await add_doc(db, case, DocType.ID_CARD, DocParty.BUYER, holder__full_name="Ioana Marin")
    await add_doc(
        db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, owner__full_name="ANDREI POPA", property__area_m2="74.50"
    )
    await add_doc(
        db,
        case,
        DocType.LAND_REGISTRY_EXTRACT,
        DocParty.OFFICE,
        owner__full_name="Andrei Popa",
        property__area_m2="74,50 mp",
        property__mortgage="no",
    )
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), case_id=case.id)


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


def by_key(rows: list[dict]) -> dict[str, dict]:
    return {r["field_key"]: r for r in rows}


async def test_fields_come_from_the_documents_and_clean_ones_confirm_in_one_click(
    api: AsyncClient, db: AsyncSession, case: CaseFile
) -> None:
    await read_case(db, case)
    await login(api, "notary")
    rows = by_key((await api.get(f"/api/cases/{case.id}/fields")).json())

    assert rows["property.area_m2"]["value"] == "74,50 mp"  # the land registry extract comes first
    assert [s["value"] for s in rows["property.area_m2"]["sources"]] == ["74.50", "74,50 mp"]
    assert (rows["seller.full_name"]["clean"], rows["property.area_m2"]["clean"]) == (True, True)
    assert (rows["buyer.full_name"]["clean"], rows["property.mortgage"]["clean"]) == (False, False)  # one source
    assert "seller_spouse.full_name" not in rows  # nothing read: no value made up

    assert (await api.post(f"/api/cases/{case.id}/fields/confirm-clean")).json() == {"confirmed": 2}
    buyer = await api.post(f"/api/fields/{rows['buyer.full_name']['id']}/confirm")
    assert buyer.json()["status"] == "confirmed" and buyer.json()["confirmed_by_id"] is not None
    assert (await api.post(f"/api/cases/{case.id}/fields/confirm-clean")).json() == {"confirmed": 0}


async def test_only_the_notary_confirms(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await read_case(db, case)
    notary = await user(db, "notary")
    [row] = [
        r
        for r in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
        if r.field_key == "buyer.full_name"
    ]
    with pytest.raises(PermissionDenied):  # the office agent never confirms, even for the notary
        await fields.confirm_field(db, actor=Actor.OFFICE_AGENT, user=notary, field_id=row.id)

    await login(api, "seller")
    assert (await api.post(f"/api/fields/{row.id}/confirm")).status_code == 403
    assert (await api.get(f"/api/cases/{case.id}/fields")).status_code == 404


async def test_a_late_document_marks_only_what_read_the_old_version(
    db: AsyncSession, case: CaseFile, tmp_path: Path
) -> None:
    await read_case(db, case)
    notary = await user(db, "notary")
    await fields.confirm_clean(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    rows = {r.field_key: r for r in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)}
    await fields.confirm_field(db, actor=Actor.NOTARY, user=notary, field_id=rows["buyer.full_name"].id)
    db.add(Draft(case_id=case.id, version=1, storage_path="drafts/1.docx"))
    await db.commit()

    late = await documents.upload(
        db,
        actor=Actor.NOTARY,
        user=notary,
        case_id=case.id,
        doc_type=DocType.PROPERTY_TITLE,
        party=DocParty.SELLER,
        filename="title.pdf",
        mime_type="application/pdf",
        data=b"%PDF late",
        root=tmp_path,
    )
    status = {
        r.field_key: r.status for r in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    }
    assert status["property.area_m2"] == status["seller.full_name"] == "out_of_date"  # both read the old title
    assert status["buyer.full_name"] == "confirmed"  # never read it
    checks_now = {
        r.check_key: r.status
        for r in await db.scalars(
            select(CheckResult).where(CheckResult.case_id == case.id).execution_options(populate_existing=True)
        )
    }
    assert checks_now[CheckKey.AREA_MATCH] == CheckStatus.OUT_OF_DATE
    assert checks_now[CheckKey.MARRIAGE] != CheckStatus.OUT_OF_DATE
    draft = await db.scalar(select(Draft).where(Draft.case_id == case.id).execution_options(populate_existing=True))
    assert draft is not None and draft.status == DraftStatus.OUT_OF_DATE

    # The agent reads the new version (68.20 m²) and runs the checks again: the area conflicts, nothing confirms.
    db.add(ExtractedField(document_id=late.id, field_key=f.AREA_M2, value="68.20"))
    db.add(ExtractedField(document_id=late.id, field_key=f.OWNER_NAME, value="Andrei Popa"))
    await db.commit()
    results = {
        r.check_key: r.status
        for r in await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id)
    }
    assert results[CheckKey.AREA_MATCH] == CheckStatus.CONFLICT
    rows = {r.field_key: r for r in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)}
    assert (rows["property.area_m2"].status, rows["property.area_m2"].clean) == ("out_of_date", False)
    confirmed = await fields.confirm_field(db, actor=Actor.NOTARY, user=notary, field_id=rows["property.area_m2"].id)
    assert confirmed.status == "confirmed"


async def conflicting_area(db: AsyncSession, case: CaseFile) -> int:
    await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="68.20")
    await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__area_m2="74,50 mp")
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), case_id=case.id)
    notary = await user(db, "notary")
    form = await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    [area] = [field for field in form if field.field_key == "property.area_m2"]
    return area.id


async def test_the_notary_picks_one_of_the_values_read(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    field_id = await conflicting_area(db, case)
    await login(api, "notary")

    foreign = await api.post(f"/api/fields/{field_id}/confirm", json={"value": "99.00"})
    assert foreign.status_code == 400 and "99.00" in foreign.json()["detail"]

    picked = await api.post(f"/api/fields/{field_id}/confirm", json={"value": "68.20"})
    assert picked.status_code == 200, picked.text
    assert (picked.json()["value"], picked.json()["status"]) == ("68.20", "confirmed")


async def test_an_agent_cannot_pick_a_value(db: AsyncSession, case: CaseFile) -> None:
    field_id = await conflicting_area(db, case)
    with pytest.raises(PermissionDenied):
        await fields.confirm_field(
            db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), field_id=field_id, value="68.20"
        )


async def test_a_picked_value_survives_the_next_checks_run(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    field_id = await conflicting_area(db, case)
    await login(api, "notary")
    # The extract is read first; the notary picks the title's value instead.
    assert (await api.post(f"/api/fields/{field_id}/confirm", json={"value": "68.20"})).status_code == 200

    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), case_id=case.id)

    [area] = [f for f in (await api.get(f"/api/cases/{case.id}/fields")).json() if f["id"] == field_id]
    assert (area["value"], area["status"]) == ("68.20", "confirmed")


async def test_a_value_only_a_replaced_version_read_cannot_be_picked(
    api: AsyncClient, db: AsyncSession, case: CaseFile
) -> None:
    field_id = await conflicting_area(db, case)
    await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, version=2, property__area_m2="74.50")
    await login(api, "notary")

    refused = await api.post(f"/api/fields/{field_id}/confirm", json={"value": "68.20"})
    assert refused.status_code == 400 and "current documents" in refused.json()["detail"]
