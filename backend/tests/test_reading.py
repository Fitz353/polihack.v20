"""Reading documents, the office agent's run after an upload, and the audit trail. Fake reader only (TEAM_PLAN
9.1): tests never call the real model."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.office_run import run_after_upload
from app.checks import fields as f
from app.models import AgentAction, CaseFile, CheckResult, Document, ExtractedField
from app.models.enums import Actor, CheckKey, DocParty, DocType
from app.reading import FakeReader, GeminiReader, ReadingError, ReadValue, parse, response_schema
from app.services import reading
from tests.conftest import add_doc, user

PDF = b"%PDF-1.7 specimen"


async def fake_bytes(_document: Document) -> bytes:
    return PDF


TITLE_VALUES = {
    DocType.PROPERTY_TITLE: [
        ReadValue(f.AREA_M2, "74.50", 2, "suprafata utila de 74,50 mp"),
        ReadValue(f.OWNER_NAME, "Andrei Popa", 1, "proprietar Popa Andrei"),
        ReadValue("seller.cnp", "1234567890123", 1, None),  # not asked for: dropped
    ]
}


async def test_reading_stores_values_with_page_and_quote(db: AsyncSession, case: CaseFile) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER)
    notary = await user(db, "notary")
    stored = await reading.read_document(
        db,
        actor=Actor.OFFICE_AGENT,
        user=notary,
        document_id=title.id,
        reader=FakeReader(TITLE_VALUES),
        load_bytes=fake_bytes,
    )
    assert {(v.field_key, v.value, v.page) for v in stored} == {
        (f.AREA_M2, "74.50", 2),
        (f.OWNER_NAME, "Andrei Popa", 1),
    }

    again = FakeReader({DocType.PROPERTY_TITLE: [ReadValue(f.AREA_M2, "74.60", 2, "74,60 mp")]})
    stored = await reading.read_document(
        db, actor=Actor.OFFICE_AGENT, user=notary, document_id=title.id, reader=again, load_bytes=fake_bytes
    )
    assert [(v.field_key, v.value) for v in stored] == [(f.AREA_M2, "74.60")]  # replaced, not added


async def test_the_run_after_upload_reads_then_checks_and_logs_both(db: AsyncSession, case: CaseFile) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER)
    await run_after_upload(db, title.id, FakeReader(TITLE_VALUES), fake_bytes)

    actions = list(await db.scalars(select(AgentAction).where(AgentAction.case_id == case.id).order_by(AgentAction.id)))
    assert [(a.tool, a.actor, a.error) for a in actions] == [
        ("read_document", Actor.OFFICE_AGENT, None),
        ("run_checks", Actor.OFFICE_AGENT, None),
    ]
    assert actions[0].on_behalf_of_user_id == case.notary_id
    assert actions[1].result is not None and actions[1].result[CheckKey.AREA_MATCH] == "missing"  # no extract yet
    assert len(list(await db.scalars(select(CheckResult).where(CheckResult.case_id == case.id)))) == 7


async def test_a_failed_read_is_logged_and_stops_the_run(db: AsyncSession, case: CaseFile) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER)
    title_id, case_id = title.id, case.id  # the failed run rolls back, which expires loaded rows
    with pytest.raises(ReadingError):
        await run_after_upload(db, title_id, FakeReader(error="The model call failed: 503"), fake_bytes)

    actions = list(await db.scalars(select(AgentAction).where(AgentAction.case_id == case_id)))
    assert [(a.tool, a.error) for a in actions] == [("read_document", "ReadingError: The model call failed: 503")]
    assert not list(await db.scalars(select(ExtractedField).where(ExtractedField.document_id == title_id)))
    assert not list(await db.scalars(select(CheckResult).where(CheckResult.case_id == case_id)))


async def test_files_are_read_only_inside_the_upload_folder(tmp_path) -> None:
    (tmp_path / "case-1").mkdir()
    (tmp_path / "case-1" / "title.pdf").write_bytes(PDF)
    assert await reading.load_from_storage(Document(id=1, storage_path="case-1/title.pdf"), tmp_path) == PDF
    for outside in ("../secret.txt", str(tmp_path.parent / "secret.txt")):
        with pytest.raises(ReadingError, match="outside the upload folder"):
            await reading.load_from_storage(Document(id=1, storage_path=outside), tmp_path)
    with pytest.raises(ReadingError, match=r"Can't open the uploaded file of document 1$"):
        await reading.load_from_storage(Document(id=1, storage_path="missing.pdf"), tmp_path)


async def test_an_unknown_document_is_logged_too(db: AsyncSession) -> None:
    with pytest.raises(LookupError):
        await run_after_upload(db, 999999, FakeReader(), fake_bytes)
    action = await db.scalar(select(AgentAction).where(AgentAction.tool == "after_upload"))
    assert action is not None and action.error is not None and "999999" in action.error


async def test_no_model_key_is_a_clear_error_and_no_call() -> None:
    with pytest.raises(ReadingError, match="No model key"):
        await GeminiReader(api_key=None).read(DocType.ID_CARD, PDF, "application/pdf")


async def test_document_types_without_checked_values_are_not_sent() -> None:
    assert await GeminiReader(api_key=None).read(DocType.FISCAL_CERTIFICATE, PDF, "application/pdf") == []


class StubModels:
    def __init__(self, answer: dict[str, Any]) -> None:
        self.answer = answer
        self.request: dict[str, Any] = {}

    async def generate_content(self, **request: Any) -> SimpleNamespace:
        self.request = request
        return SimpleNamespace(text=json.dumps(self.answer))


async def test_gemini_reader_asks_for_the_checked_keys_and_parses_the_answer() -> None:
    models = StubModels(
        {"fields": [{"key": f.HOLDER_NAME, "value": " Andrei Popa ", "page": 1, "quote": "POPA ANDREI"}]}
    )
    reader = GeminiReader(api_key=None, client=SimpleNamespace(aio=SimpleNamespace(models=models)))
    values = await reader.read(DocType.ID_CARD, PDF, "application/pdf")

    assert values == [ReadValue(f.HOLDER_NAME, "Andrei Popa", 1, "POPA ANDREI")]
    prompt = models.request["contents"][1]
    assert f.HOLDER_NAME in prompt and f.EXPIRY_DATE in prompt
    schema = models.request["config"].response_json_schema
    assert schema == response_schema((f.HOLDER_NAME, f.EXPIRY_DATE))


def test_parse_drops_unknown_repeated_and_blank_values() -> None:
    keys = (f.AREA_M2, f.OWNER_NAME)
    text = json.dumps(
        {
            "fields": [
                {"key": f.AREA_M2, "value": "74.50", "page": 2, "quote": "74,50"},
                {"key": f.AREA_M2, "value": "99", "page": 3, "quote": "99"},
                {"key": f.OWNER_NAME, "value": "  ", "page": 1, "quote": ""},
                {"key": "other", "value": "x", "page": 1, "quote": "x"},
            ]
        }
    )
    assert parse(text, keys) == [ReadValue(f.AREA_M2, "74.50", 2, "74,50")]
    with pytest.raises(ReadingError):
        parse("not json", keys)


async def test_endpoints(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    await run_after_upload(db, title.id, FakeReader(TITLE_VALUES), fake_bytes)

    assert (await api.get(f"/api/documents/{title.id}/fields")).status_code == 401
    await api.post("/api/auth/login", json={"username": "seller"})
    assert (await api.get("/api/agent-actions")).status_code == 403

    await api.post("/api/auth/login", json={"username": "notary"})
    fields = await api.get(f"/api/documents/{title.id}/fields")
    actions = await api.get("/api/agent-actions", params={"case_id": case.id})
    assert fields.status_code == 200
    assert {v["field_key"] for v in fields.json()} == {f.AREA_M2, f.OWNER_NAME}
    assert [a["tool"] for a in actions.json()] == ["run_checks", "read_document"]  # newest first
    assert (await api.get("/api/documents/999999/fields")).status_code == 404
