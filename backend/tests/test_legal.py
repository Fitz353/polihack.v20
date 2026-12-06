"""Legal questions: the checks open them, only the notary decides, and an open one blocks the draft."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CaseFile
from app.models.enums import Actor, DocParty, DocType
from app.policy import PermissionDenied
from app.services import checks, legal
from tests.conftest import add_doc, user


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_the_checks_open_questions_once_and_the_notary_decides(
    api: AsyncClient, db: AsyncSession, case: CaseFile
) -> None:
    case.facts = {**case.facts, "seller": {"married": True, "divorced": False}}
    await db.commit()
    await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__mortgage="Ipoteca BCR 2019")
    notary = await user(db, "notary")
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id)
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=notary, case_id=case.id)  # no duplicates

    await login(api, "notary")
    questions = (await api.get(f"/api/cases/{case.id}/legal-questions")).json()
    assert sorted(q["kind"] for q in questions) == ["mortgage", "spouse_consent"]
    assert all(q["status"] == "open" for q in questions)
    assert "Ipoteca BCR 2019" in next(q["question"] for q in questions if q["kind"] == "mortgage")

    spouse = next(q for q in questions if q["kind"] == "spouse_consent")
    blocked = await api.post(f"/api/cases/{case.id}/drafts")
    assert blocked.status_code == 409 and spouse["id"] in blocked.json()["open_legal_questions"]

    assert (await api.post(f"/api/legal-questions/{spouse['id']}/decide", json={"decision": " "})).status_code == 409
    decided = await api.post(f"/api/legal-questions/{spouse['id']}/decide", json={"decision": "Consent needed"})
    assert (decided.json()["status"], decided.json()["decision"]) == ("decided", "Consent needed")
    again = await api.post(f"/api/legal-questions/{spouse['id']}/decide", json={"decision": "No"})
    assert again.status_code == 409

    with pytest.raises(PermissionDenied):  # never the office agent
        await legal.decide(db, actor=Actor.OFFICE_AGENT, user=notary, question_id=spouse["id"], decision="x")
    await login(api, "seller")
    assert (await api.get(f"/api/cases/{case.id}/legal-questions")).status_code == 404


async def test_a_clean_case_opens_no_question(db: AsyncSession, case: CaseFile) -> None:
    await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__mortgage="no")
    notary = await user(db, "notary")
    await checks.run_checks(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
    assert await legal.list_questions(db, actor=Actor.NOTARY, user=notary, case_id=case.id) == []
