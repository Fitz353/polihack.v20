"""Uploading documents: versions, who may upload what, the after-upload run, and downloading the file."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.case_work import after_upload_job, upload_root
from app.main import app
from app.models import CaseFile, CaseParty, Document
from app.models.enums import PartyRole
from tests.conftest import user

PDF = b"%PDF-1.7 specimen"


@pytest.fixture
async def started(tmp_path: Path) -> AsyncIterator[list[int]]:
    """The document ids the after-upload run was started for; files go to a temporary folder."""
    runs: list[int] = []

    async def fake_run(document_id: int) -> None:
        runs.append(document_id)

    app.dependency_overrides[after_upload_job] = lambda: fake_run
    app.dependency_overrides[upload_root] = lambda: tmp_path
    yield runs
    app.dependency_overrides.pop(after_upload_job, None)
    app.dependency_overrides.pop(upload_root, None)


async def send(api: AsyncClient, case_id: int, doc_type: str, party: str, body: bytes = PDF, mime="application/pdf"):
    return await api.post(
        f"/api/cases/{case_id}/documents",
        data={"doc_type": doc_type, "party": party},
        files={"file": ("titlu proprietate.pdf", body, mime)},
    )


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_an_upload_is_stored_versioned_and_starts_the_agent(
    api: AsyncClient, db: AsyncSession, case: CaseFile, started: list[int]
) -> None:
    assert (await send(api, case.id, "property_title", "seller")).status_code == 401
    await login(api, "notary")

    first = await send(api, case.id, "property_title", "seller")
    assert first.status_code == 201, first.text
    second = await send(api, case.id, "property_title", "seller", body=PDF + b" v2")
    assert (first.json()["version"], second.json()["version"]) == (1, 2)
    assert started == [first.json()["id"], second.json()["id"]]

    versions = list(await db.scalars(select(Document).where(Document.case_id == case.id).order_by(Document.version)))
    assert [(d.version, d.is_current) for d in versions] == [(1, False), (2, True)]

    file = await api.get(f"/api/documents/{second.json()['id']}/file")
    assert file.status_code == 200 and file.content == PDF + b" v2"
    assert file.headers["content-type"] == "application/pdf"


async def test_bad_files_are_rejected(api: AsyncClient, case: CaseFile, started: list[int]) -> None:
    await login(api, "notary")
    wrong_type = await send(api, case.id, "id_card", "seller", body=b"hello", mime="text/plain")
    empty = await send(api, case.id, "id_card", "seller", body=b"")
    assert (wrong_type.status_code, empty.status_code) == (400, 400)
    assert "PDF" in wrong_type.json()["detail"]
    assert started == []


async def test_a_seller_uploads_only_their_side(
    api: AsyncClient, db: AsyncSession, case: CaseFile, started: list[int]
) -> None:
    db.add(CaseParty(case_id=case.id, user_id=(await user(db, "seller")).id, party_role=PartyRole.SELLER))
    await db.commit()

    await login(api, "seller")
    own = await send(api, case.id, "id_card", "seller")
    assert own.status_code == 201
    assert (await send(api, case.id, "id_card", "buyer")).status_code == 403
    assert (await send(api, case.id, "land_registry_extract", "office")).status_code == 403

    await login(api, "buyer")  # not a party: can't upload or download
    assert (await send(api, case.id, "id_card", "buyer")).status_code == 404
    assert (await api.get(f"/api/documents/{own.json()['id']}/file")).status_code == 404
