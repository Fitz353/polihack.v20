"""Requests to the clients: the notary or the office agent asks, only the addressee answers, once."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.a2a_messages import A2AMessage, ClarificationRequest, DocumentRequest
from app.agent import assistant_link, office_agent
from app.config import settings
from app.models import AgentAction, CaseFile
from app.models.enums import DocParty, DocType
from tests.conftest import add_doc, user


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
    case_id = case.id  # read now: the failed step rolls back, which expires loaded rows
    result = await office_agent.create_request(
        case_id, "seller", "document", "The ID photo is unreadable", tool_context, doc_type="id_card"
    )
    assert result["status"] == "open"
    bad = await office_agent.create_request(case_id, "cousin", "document", "x", tool_context, doc_type="id_card")
    assert "error" in bad  # the model is told, nothing is stored

    ours = (AgentAction.tool == "create_request", AgentAction.case_id == case_id)  # not the dev database's demo rows
    actions = list(await db.scalars(select(AgentAction).where(*ours)))
    assert [(a.error is None, a.thread_id) for a in actions] == [(True, "thread-1"), (False, "thread-1")]


async def test_the_addressees_assistant_is_told_over_a2a(
    db: AsyncSession,
    case: CaseFile,
    parties: dict[str, int],
    tool_context: Any,
    a2a_sent: list[tuple[int, A2AMessage]],
) -> None:
    tool_context.state[office_agent.USER_KEY] = (await user(db, "notary")).id
    document = await office_agent.create_request(
        case.id, "seller", "document", "The ID photo is unreadable", tool_context, doc_type="id_card"
    )
    question = await office_agent.create_request(case.id, "buyer", "clarification", "Are you married?", tool_context)
    assert document["assistant_notified"] is True and question["assistant_notified"] is True

    [(seller_id, sent_document), (buyer_id, sent_question)] = a2a_sent
    assert seller_id == parties["seller"] and buyer_id == parties["buyer"]
    assert isinstance(sent_document, DocumentRequest)
    assert (sent_document.request_id, sent_document.doc_type, sent_document.party) == (
        document["request_id"],
        "id_card",
        "seller",
    )
    assert sent_document.reason == "The ID photo is unreadable" and sent_document.case_id == case.id
    assert isinstance(sent_question, ClarificationRequest) and sent_question.question == "Are you married?"


async def test_a_failed_notification_is_logged_and_told_never_claimed(
    db: AsyncSession, case: CaseFile, parties: dict[str, int], tool_context: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def unreachable(_client_user_id: int, _message: A2AMessage) -> str:
        raise ConnectionError("agent 2 is down")

    monkeypatch.setattr(assistant_link, "send", unreachable)
    tool_context.state[office_agent.USER_KEY] = (await user(db, "notary")).id
    case_id = case.id  # read now: the failed step rolls back, which expires loaded rows
    result = await office_agent.create_request(case_id, "seller", "clarification", "Are you married?", tool_context)
    assert result["status"] == "open"  # the request is stored and shows in the seller's app
    assert result["assistant_notified"] is False and "agent 2 is down" in result["notify_error"]

    ours = (AgentAction.tool == "notify_assistant", AgentAction.case_id == case_id)  # not the dev database's demo rows
    [action] = await db.scalars(select(AgentAction).where(*ours))
    assert action.args == {"request_id": result["request_id"]} and action.case_id == case_id
    assert action.error == "ConnectionError: agent 2 is down"


async def test_without_the_service_token_nothing_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agent2_service_token", None)
    message = ClarificationRequest(sent_at=datetime.now(UTC), case_id=1, request_id=1, question="?")
    with pytest.raises(assistant_link.NotDelivered, match="AGENT2_SERVICE_TOKEN"):
        await assistant_link.send_over_a2a(2, message)
