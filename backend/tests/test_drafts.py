"""The draft: generated from confirmed data only, approved or sent back by the notary, and a late document makes
it out of date and reopens the case (product.md 3, steps 7-9)."""

import io
from collections.abc import Iterator
from pathlib import Path

import pytest
from docx import Document as Docx
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.case_work import upload_root
from app.main import app
from app.models import CaseFile
from app.models.enums import Actor, DocParty, DocType
from app.policy import PermissionDenied
from app.services import checks, documents, drafts, fields
from tests.conftest import add_doc, user


@pytest.fixture
def root(tmp_path: Path) -> Iterator[Path]:
    app.dependency_overrides[upload_root] = lambda: tmp_path
    yield tmp_path
    app.dependency_overrides.pop(upload_root, None)


async def read_and_confirm(db: AsyncSession, case: CaseFile) -> None:
    """A case whose documents were read and whose every field the notary confirmed."""
    await add_doc(db, case, DocType.ID_CARD, DocParty.SELLER, holder__full_name="Andrei Popa")
    await add_doc(db, case, DocType.ID_CARD, DocParty.BUYER, holder__full_name="Ioana Marin")
    for doc_type, party in (
        (DocType.PROPERTY_TITLE, DocParty.SELLER),
        (DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE),
    ):
        await add_doc(
            db,
            case,
            doc_type,
            party,
            owner__full_name="Andrei Popa",
            property__cadastral_number="123456",
            property__area_m2="74.50",
            property__area_type="utila",
            property__mortgage="no",
        )
    notary = await user(db, "notary")
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id)
    for row in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id):
        await fields.confirm_field(db, actor=Actor.NOTARY, user=notary, field_id=row.id)


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


def text_of(docx: bytes) -> str:
    return "\n".join(p.text for p in Docx(io.BytesIO(docx)).paragraphs)


async def test_nothing_confirmed_blocks_the_draft_with_the_list(api: AsyncClient, case: CaseFile, root: Path) -> None:
    await login(api, "notary")
    blocked = await api.post(f"/api/cases/{case.id}/drafts")
    assert blocked.status_code == 409
    assert "seller.full_name" in blocked.json()["unconfirmed_fields"]
    assert (await api.get(f"/api/cases/{case.id}/drafts/current")).status_code == 404


async def test_generate_approve_and_a_late_document(
    api: AsyncClient, db: AsyncSession, case: CaseFile, root: Path
) -> None:
    await read_and_confirm(db, case)
    await login(api, "notary")
    made = await api.post(f"/api/cases/{case.id}/drafts")
    assert made.status_code == 201, made.text
    draft = made.json()
    assert (draft["version"], draft["status"]) == (1, "generated")

    file = await api.get(f"/api/drafts/{draft['id']}/file")
    text = text_of(file.content)
    assert "Andrei Popa" in text and "Ioana Marin" in text and "123456" in text
    assert "consimțământul" not in text  # the seller isn't married: no spouse section
    assert "ipotecă" not in text  # no mortgage

    approved = await api.post(f"/api/drafts/{draft['id']}/approve")
    assert approved.json()["status"] == "approved"
    assert (await api.get(f"/api/cases/{case.id}")).json()["status"] == "approved"
    assert (await api.post(f"/api/drafts/{draft['id']}/approve")).status_code == 409

    notary = await user(db, "notary")
    await documents.upload(
        db,
        actor=Actor.NOTARY,
        user=notary,
        case_id=case.id,
        doc_type=DocType.PROPERTY_TITLE,
        party=DocParty.SELLER,
        filename="t.pdf",
        mime_type="application/pdf",
        data=b"%PDF late",
        root=root,
    )
    assert (await api.get(f"/api/cases/{case.id}/drafts/current")).json()["status"] == "out_of_date"
    assert (await api.get(f"/api/cases/{case.id}")).json()["status"] == "open"


async def test_a_married_seller_needs_the_spouse_confirmed(db: AsyncSession, case: CaseFile, root: Path) -> None:
    case.facts = {**case.facts, "seller": {"married": True, "divorced": False}}
    await db.commit()
    await read_and_confirm(db, case)
    with pytest.raises(drafts.NotReady) as blocked:
        await drafts.generate(db, actor=Actor.NOTARY, user=await user(db, "notary"), case_id=case.id, root=root)
    assert blocked.value.blocked.unconfirmed_fields == ["seller_spouse.full_name"]


async def test_the_agent_generates_but_only_the_notary_decides(
    api: AsyncClient, db: AsyncSession, case: CaseFile, root: Path
) -> None:
    await read_and_confirm(db, case)
    notary = await user(db, "notary")
    draft = await drafts.generate(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id, root=root)
    with pytest.raises(PermissionDenied):
        await drafts.approve(db, actor=Actor.OFFICE_AGENT, user=notary, draft_id=draft.id)

    await login(api, "seller")
    assert (await api.post(f"/api/drafts/{draft.id}/approve")).status_code == 403

    await login(api, "notary")
    assert (await api.post(f"/api/drafts/{draft.id}/send-back", json={"comment": " "})).status_code == 409
    sent = await api.post(f"/api/drafts/{draft.id}/send-back", json={"comment": "Fix the area type"})
    assert (sent.json()["status"], sent.json()["comment"]) == ("sent_back", "Fix the area type")
