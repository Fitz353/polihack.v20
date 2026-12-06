"""NOTARLY over MCP (/api/mcp/): the caller from the login or the office's MCP token, the policy as the MCP agent,
and the compare_documents app with its ui:// view (TEAM_PLAN 3.3)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.main import app
from app.mcp import server as mcp_server
from app.models import AgentAction, CaseFile
from app.models.enums import Actor, ContractType, PropertyType
from tests.test_office_views import late_title

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


@pytest.fixture
async def mcp(db: AsyncSession, api: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    """The api client (its login cookie), with the MCP endpoint's session manager running and the test's db."""

    @asynccontextmanager
    async def test_session() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setattr(mcp_server, "open_session", test_session)
    yield api


def running():
    """The MCP endpoint's session manager, entered and left in the same task (the test's own)."""
    return mcp_server.http_app.lifespan(app)


async def rpc(client: AsyncClient, method: str, params: dict[str, Any] | None = None, **headers: str) -> dict[str, Any]:
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    async with running():
        response = await client.post("/api/mcp/", json=body, headers={**HEADERS, **headers})
    assert response.status_code == 200, response.text
    return response.json()


async def call(client: AsyncClient, tool: str, **arguments: Any) -> dict[str, Any]:
    return (await rpc(client, "tools/call", {"name": tool, "arguments": arguments}))["result"]


async def login(client: AsyncClient, username: str) -> None:
    assert (await client.post("/api/auth/login", json={"username": username})).status_code == 200


async def test_the_comparison_tool_names_its_app(mcp: AsyncClient) -> None:
    tools = {t["name"]: t for t in (await rpc(mcp, "tools/list"))["result"]["tools"]}
    assert {"list_cases", "run_checks", "compare_documents"} <= set(tools)
    assert tools["compare_documents"]["_meta"]["ui"]["resourceUri"] == mcp_server.COMPARE_UI

    [view] = (await rpc(mcp, "resources/read", {"uri": mcp_server.COMPARE_UI}))["result"]["contents"]
    assert view["mimeType"].startswith("text/html") and "ui/initialize" in view["text"]
    assert "<script src" not in view["text"]  # no outside scripts


async def test_the_notary_sees_the_conflict_side_by_side(mcp: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    await late_title(db, case)
    await login(mcp, "notary")

    result = await call(mcp, "compare_documents", case_id=case.id)

    assert not result.get("isError"), result
    data = result["structuredContent"]
    [conflict] = data["conflicts"]
    assert conflict["field"] == "Property area m2" and not conflict["confirmed"]
    assert {conflict["left"]["value"], conflict["right"]["value"]} == {"68.20", "74,50 mp"}
    assert {conflict["left"]["document"], conflict["right"]["document"]} == {"Property title", "Land registry extract"}
    row = await db.scalar(
        select(AgentAction).where(AgentAction.tool == "compare_documents").order_by(AgentAction.id.desc())
    )
    assert row is not None and row.actor == Actor.MCP_AGENT and row.case_id == case.id


async def test_without_a_login_or_token_nothing_is_read(mcp: AsyncClient, case: CaseFile) -> None:
    result = await call(mcp, "compare_documents", case_id=case.id)
    assert result["isError"] and "Not logged in" in result["content"][0]["text"]


async def test_a_client_sees_no_case_of_others(mcp: AsyncClient, db: AsyncSession, case: CaseFile) -> None:
    db.add(
        CaseFile(
            number="NTR-OTHER-1",
            notary_id=case.notary_id,
            contract_type=ContractType.APARTMENT_SALE,
            property_type=PropertyType.APARTMENT,
        )
    )
    await db.commit()
    other = await db.scalar(select(CaseFile).where(CaseFile.number == "NTR-OTHER-1"))
    assert other is not None
    await login(mcp, "buyer")
    result = await call(mcp, "compare_documents", case_id=other.id)
    assert result["isError"]


async def test_the_office_token_acts_as_the_notary(
    mcp: AsyncClient, case: CaseFile, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "mcp_token", SecretStr("office-token"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as outside:
        refused = await rpc(outside, "tools/call", {"name": "list_cases", "arguments": {}}, authorization="Bearer nope")
        assert refused["result"]["isError"]
        listed = await rpc(
            outside, "tools/call", {"name": "list_cases", "arguments": {}}, authorization="Bearer office-token"
        )
    assert case.number in [c["number"] for c in listed["result"]["structuredContent"]["result"]]
