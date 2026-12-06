"""The office agent's messages reach agent 2 over A2A, only with the service token, in the named client's session.
A real A2A client against the app in-process; the office message is handled by code, so no model is called."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from a2a.client import ClientConfig, create_client
from a2a.server.context import ServerCallContext
from a2a.types import Message, Part, Role, SendMessageRequest, Task, TaskState
from google.adk.sessions import DatabaseSessionService
from google.protobuf.json_format import ParseDict
from google.protobuf.struct_pb2 import Value
from pydantic import SecretStr

from app.a2a_messages import A2AMessage, DocumentRequest, StatusUpdate
from app.config import settings
from app.main import app, engine, store

TOKEN = "test-service-token"
CLIENT = "990001"  # a user id no real session uses; its session is deleted after the test


@pytest.fixture
async def running(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[None]:
    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    async with app.router.lifespan_context(app):
        yield


def office(token: str = TOKEN) -> httpx.AsyncClient:
    headers = {"Authorization": f"Bearer {token}", "X-On-Behalf-Of": CLIENT}
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers)


async def send(message: A2AMessage, context_id: str) -> Task:
    """What the backend's app/agent/assistant_link.py sends: one DataPart, in the client's context."""
    request = SendMessageRequest(
        message=Message(
            role=Role.ROLE_USER,
            message_id=message.message_id,
            context_id=context_id,
            parts=[Part(data=ParseDict(message.model_dump(mode="json"), Value()))],
        )
    )
    async with office() as http:
        client = await create_client("http://test", ClientConfig(httpx_client=http, streaming=False))
        [response] = [r async for r in client.send_message(request)]
    return response.task


def said(task: Task) -> str:
    return " ".join(part.text for artifact in task.artifacts for part in artifact.parts if part.text)


async def test_without_the_token_only_the_agent_card_is_open(running: None) -> None:
    async with office("wrong") as http:
        assert (await http.get("/.well-known/agent-card.json")).status_code == 200
        assert (await http.get("/health")).status_code == 200
        assert (await http.post("/", json={"jsonrpc": "2.0", "id": 1, "method": "SendMessage"})).status_code == 401
    async with office() as http:
        no_client = await http.post("/", headers={"X-On-Behalf-Of": "me"}, json={})
        assert no_client.status_code == 401


async def test_a_document_request_lands_in_the_clients_session(running: None) -> None:
    context_id = str(uuid4())  # A2A context ids are UUIDs (a2a_task.context_id is 36 characters)
    sessions = DatabaseSessionService(db_engine=engine)
    tasks: list[Task] = []
    try:
        request = DocumentRequest(
            sent_at=datetime.now(UTC), case_id=1, request_id=5, doc_type="id_card", party="seller", reason="Unreadable"
        )
        tasks.append(await send(request, context_id))
        assert tasks[0].status.state == TaskState.TASK_STATE_COMPLETED
        assert "Noted request 5 (document: id_card)" in said(tasks[0])

        tasks.append(await send(StatusUpdate(sent_at=datetime.now(UTC), summary="x"), context_id))
        assert "Not handled yet: status_update" in said(tasks[1])

        # The session belongs to the client the office named, so the client's later chat sees the message.
        session = await sessions.get_session(app_name="client_assistant", user_id=CLIENT, session_id=context_id)
        assert session is not None and len(session.events) == 4  # two messages in, two acknowledgements
    finally:
        await sessions.delete_session(app_name="client_assistant", user_id=CLIENT, session_id=context_id)
        for task in tasks:
            await store.delete(task.id, ServerCallContext())
