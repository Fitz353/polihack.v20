"""Requests to the clients: the notary or the office agent asks, only the addressee answers, once."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import office_agent
from app.models import AgentAction, CaseFile, CaseParty
from app.models.enums import DocParty, DocType, PartyRole
from tests.conftest import add_doc, user


@pytest.fixture
async def parties(db: AsyncSession, case: CaseFile) -> dict[str, int]:
    ids = {name: (await user(db, name)).id for name in ("seller", "buyer")}
    db.add_all(
        [
            CaseParty(case_id=case.id, user_id=ids["seller"], party_role=PartyRole.SELLER),
            CaseParty(case_id=case.id, user_id=ids["buyer"], party_role=PartyRole.BUYER),
        ]
    )
    await db.commit()
    return ids


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_the_notary_asks_and_only_the_addressee_answers(
    api: AsyncClient, db: AsyncSession, case: CaseFile, parties: dict[str, int]
) -> None:
    await login(api, "notary")
    url = f"/api/cases/{case.id}/requests"
    sent = await api.post(
        url, json={"to_user_id": parties["seller"], "kind": "document", "doc_type": "id_card", "message": "Clearer ID"}
    )
    assert sent.status_code == 201 and sent.json()["created_by_actor"] == "notary"
    no_type = {"to_user_id": parties["seller"], "kind": "document", "message": "x"}
    assert (await api.post(url, json=no_type)).status_code == 400
    stranger = {"to_user_id": (await user(db, "notary")).id, "kind": "clarification", "message": "x"}
    assert (await api.post(url, json=stranger)).status_code == 400

    request_id = sent.json()["id"]
    await login(api, "buyer")
    assert (await api.get(url)).json() == []  # not addressed to the buyer
    assert (await api.post(f"/api/requests/{request_id}/answer", json={"answer_text": "x"})).status_code == 404
    assert (await api.post(url, json={**no_type, "doc_type": "id_card"})).status_code == 403  # clients don't ask

    await login(api, "seller")
    assert [r["id"] for r in (await api.get(url)).json()] == [request_id]
    assert (await api.post(f"/api/requests/{request_id}/answer", json={})).status_code == 400
    buyer_doc = await add_doc(db, case, DocType.ID_CARD, DocParty.BUYER)
    other_side = await api.post(f"/api/requests/{request_id}/answer", json={"answer_document_id": buyer_doc.id})
    assert other_side.status_code == 403
    own = await add_doc(db, case, DocType.ID_CARD, DocParty.SELLER)
    answered = await api.post(f"/api/requests/{request_id}/answer", json={"answer_document_id": own.id})
    assert answered.json()["status"] == "answered" and answered.json()["answer_document_id"] == own.id
    again = await api.post(f"/api/requests/{request_id}/answer", json={"answer_text": "again"})
    assert again.status_code == 400


@pytest.fixture
def tool_context(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> Any:
    @asynccontextmanager
    async def test_session() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setattr(office_agent, "open_session", test_session)
    return SimpleNamespace(state={}, session=SimpleNamespace(id="thread-1"))


async def test_the_office_agent_asks_a_side_never_a_user_id(
    db: AsyncSession, case: CaseFile, parties: dict[str, int], tool_context: Any
) -> None:
    tool_context.state[office_agent.USER_KEY] = (await user(db, "notary")).id
    result = await office_agent.create_request(
        case.id, "seller", "document", "The ID photo is unreadable", tool_context, doc_type="id_card"
    )
    assert result["status"] == "open"
    bad = await office_agent.create_request(case.id, "cousin", "document", "x", tool_context, doc_type="id_card")
    assert "error" in bad  # the model is told, nothing is stored

    actions = list(await db.scalars(select(AgentAction).where(AgentAction.tool == "create_request")))
    assert [(a.error is None, a.thread_id) for a in actions] == [(True, "thread-1"), (False, "thread-1")]
