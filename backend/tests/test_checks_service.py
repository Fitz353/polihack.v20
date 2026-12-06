"""Running and listing the checks through the service and the REST endpoints, on the real database."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks import fields as f
from app.models import AppUser, CaseFile, CheckResult
from app.models.enums import Actor, CheckKey, DocParty, DocType
from app.policy import PermissionDenied
from app.seed import seed
from app.services import checks
from tests.conftest import add_doc, user


@pytest.fixture(autouse=True)
async def seeded(db: AsyncSession) -> None:
    await seed(db)


async def statuses(db: AsyncSession, case: CaseFile) -> dict[str, str]:
    notary = await user(db, "notary")
    results = await checks.run_checks(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    return {r.check_key: r.status for r in results}


async def test_run_stores_one_result_per_check_with_the_versions_it_read(db: AsyncSession, case: CaseFile) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    extract = await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__area_m2="74.5")

    assert (await statuses(db, case))[CheckKey.AREA_MATCH] == "passed"
    notary = await user(db, "notary")
    results = await checks.list_checks(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    area = next(r for r in results if r.check_key == CheckKey.AREA_MATCH)
    assert len(results) == 7
    assert area.document_ids == sorted([title.id, extract.id])


async def test_a_late_document_replaces_the_results_and_their_links(db: AsyncSession, case: CaseFile) -> None:
    await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__area_m2="74.50")
    await statuses(db, case)
    late = await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, version=2, **{f.AREA_M2: "68.20"})

    assert (await statuses(db, case))[CheckKey.AREA_MATCH] == "conflict"
    rows = list(await db.scalars(select(CheckResult).where(CheckResult.case_id == case.id)))
    notary = await user(db, "notary")
    area = next(
        r
        for r in await checks.list_checks(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
        if r.check_key == CheckKey.AREA_MATCH
    )
    assert len(rows) == 7  # replaced, not duplicated
    assert late.id in area.document_ids


async def test_the_office_agent_may_run_checks_for_its_notary(db: AsyncSession, case: CaseFile) -> None:
    notary = await user(db, "notary")
    results = await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id)
    assert len(results) == 7


async def test_a_seller_or_their_assistant_may_not(db: AsyncSession, case: CaseFile) -> None:
    seller = await user(db, "seller")
    for actor in (Actor.SELLER, Actor.CLIENT_ASSISTANT):
        with pytest.raises(PermissionDenied):
            await checks.run_checks(db, actor=actor, user=seller, case_id=case.id)


async def test_another_notarys_case_is_not_found(db: AsyncSession, case: CaseFile) -> None:
    other = AppUser(username="other-notary", display_name="Other", role="notary")
    db.add(other)
    await db.flush()
    with pytest.raises(checks.CaseNotFound):
        await checks.run_checks(db, actor=Actor.NOTARY, user=other, case_id=case.id)


async def test_endpoints(api: AsyncClient, case: CaseFile) -> None:
    assert (await api.get(f"/api/cases/{case.id}/checks")).status_code == 401

    await api.post("/api/auth/login", json={"username": "seller"})
    assert (await api.post(f"/api/cases/{case.id}/checks/run")).status_code == 403

    await api.post("/api/auth/login", json={"username": "notary"})
    ran = await api.post(f"/api/cases/{case.id}/checks/run")
    listed = await api.get(f"/api/cases/{case.id}/checks")
    assert ran.status_code == 200
    assert listed.json() == ran.json()
    assert {r["check_key"] for r in ran.json()} == {k.value for k in CheckKey}
    assert (await api.get("/api/cases/999999/checks")).status_code == 404
