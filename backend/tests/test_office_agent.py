"""The office agent's chat over AG-UI (/api/agent) and its open approvals, on the fake model (TEAM_PLAN 9.1)."""

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from google.adk.tools import FunctionTool
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import office_agent
from app.agent.fake_model import OfficeFakeModel
from app.agent.office_agent import MissingKeyModel
from app.models import AgentAction, AppUser, CaseFile
from app.models.enums import Actor, DocParty, DocType, Role
from tests.conftest import add_doc


async def needs_approval(case_id: int) -> dict[str, Any]:
    """Test-only tool that waits for the user's approval (no real approval-gated tool exists in Phase 1)."""
    return {"approved_for_case": case_id}


@pytest.fixture(autouse=True)
def fake_agent(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    @asynccontextmanager
    async def test_session() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setattr(office_agent, "open_session", test_session)
    monkeypatch.setattr(office_agent.root_agent, "model", OfficeFakeModel())
    tools = [*office_agent.TOOLS, FunctionTool(needs_approval, require_confirmation=True)]
    monkeypatch.setattr(office_agent.root_agent, "tools", tools)


async def chat(api: AsyncClient, thread_id: str, text: str = "", **extra: Any) -> list[dict[str, Any]]:
    """One AG-UI run; returns its events."""
    body = {
        "threadId": thread_id,
        "runId": str(uuid.uuid4()),
        "state": extra.pop("state", {}),
        "messages": [{"id": str(uuid.uuid4()), "role": "user", "content": text}] if text else [],
        "tools": [],
        "context": [],
        "forwardedProps": {},
        **extra,
    }
    response = await api.post("/api/agent", json=body, headers={"accept": "text/event-stream"})
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


def said(events: list[dict[str, Any]]) -> str:
    return "".join(e.get("delta", "") for e in events if e["type"] == "TEXT_MESSAGE_CONTENT")


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_the_notary_asks_and_the_agent_runs_the_checks(api: AsyncClient, db: AsyncSession, case: CaseFile):
    await login(api, "notary")
    thread, case_id, notary_id = str(uuid.uuid4()), case.id, case.notary_id

    events = await chat(api, thread, f"run checks for case {case_id}")

    assert any(e["type"] == "TOOL_CALL_START" and e["toolCallName"] == "run_checks" for e in events)
    assert said(events).startswith("Done: run_checks")
    assert events[-1]["type"] == "RUN_FINISHED"
    action = await db.scalar(select(AgentAction).where(AgentAction.thread_id == thread))
    assert action is not None
    assert (action.actor, action.tool, action.on_behalf_of_user_id, action.error) == (
        Actor.OFFICE_AGENT,
        "run_checks",
        notary_id,
        None,
    )


async def test_a_client_cannot_choose_who_it_is(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await login(api, "notary")
    thread = str(uuid.uuid4())
    forged = {office_agent.USER_KEY: 999999, "user_id": 999999}
    await chat(api, thread, f"show checks for case {case.id}", state=forged)
    action = await db.scalar(select(AgentAction).where(AgentAction.thread_id == thread))
    assert action is not None and action.on_behalf_of_user_id == case.notary_id


async def test_a_failed_tool_is_reported_as_an_error(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await login(api, "notary")
    thread = str(uuid.uuid4())
    events = await chat(api, thread, "run checks for case 999999")
    assert "CaseNotFound" in said(events)
    action = await db.scalar(select(AgentAction).where(AgentAction.thread_id == thread))
    assert action is not None and action.error is not None


async def test_only_a_logged_in_notary_may_chat(api: AsyncClient, case: CaseFile) -> None:
    body = {"threadId": "t", "runId": "r", "state": {}, "messages": [], "tools": [], "context": []}
    assert (await api.post("/api/agent", json={**body, "forwardedProps": {}})).status_code == 401
    await login(api, "seller")
    assert (await api.post("/api/agent", json={**body, "forwardedProps": {}})).status_code == 403
    assert (await api.get("/api/agent/approvals", params={"thread_id": "t"})).status_code == 403


async def test_open_approvals_come_back_after_a_refresh(api: AsyncClient, case: CaseFile) -> None:
    await login(api, "notary")
    thread = str(uuid.uuid4())
    await chat(api, thread, f"approve case {case.id}")

    pending = (await api.get("/api/agent/approvals", params={"thread_id": thread})).json()
    assert [(p["tool"], p["args"]) for p in pending] == [("needs_approval", {"case_id": case.id})]

    resume = [{"interruptId": pending[0]["call_id"], "status": "resolved", "payload": {"confirmed": True}}]
    events = await chat(api, thread, resume=resume)
    assert "approved_for_case" in said(events)
    assert (await api.get("/api/agent/approvals", params={"thread_id": thread})).json() == []


async def test_reading_a_documents_fields_shows_in_the_case_activity(
    api: AsyncClient, db: AsyncSession, case: CaseFile
) -> None:
    title = await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    await login(api, "notary")
    await chat(api, str(uuid.uuid4()), f"fields of document {title.id}")
    actions = (await api.get("/api/agent-actions", params={"case_id": case.id})).json()
    assert [a["tool"] for a in actions] == ["document_fields"]


async def test_another_notary_sees_nothing_of_my_thread(api: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    db.add(AppUser(username="notary-b", display_name="Other notary", role=Role.NOTARY))
    await db.commit()
    await login(api, "notary")
    thread = str(uuid.uuid4())
    await chat(api, thread, f"approve case {case.id}")
    assert len((await api.get("/api/agent/approvals", params={"thread_id": thread})).json()) == 1

    await login(api, "notary-b")
    assert (await api.get("/api/agent/approvals", params={"thread_id": thread})).json() == []
    state = await api.post("/api/agents/state", json={"threadId": thread})
    assert state.status_code == 200 and state.json()["messages"] == []


async def test_without_a_key_the_model_says_so() -> None:
    with pytest.raises(RuntimeError, match="No model key"):
        async for _ in MissingKeyModel().generate_content_async(None):  # type: ignore[arg-type]
            pass
