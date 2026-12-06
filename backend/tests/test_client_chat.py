"""The client's chat with their assistant, relayed over A2A (/api/my-assistant). Agent 2 is faked at the module's
seam; the task shapes below are what agent 2 returned behind ADK's to_a2a on its scripted model (a text turn, a
paused answer_request, the client's no), plus a message the office's agent sent."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from a2a.types import Message, Task
from google.protobuf.json_format import MessageToDict, ParseDict
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import client_chat
from app.agent.assistant_link import NotDelivered, context_id
from app.models import AgentAction, CaseFile
from app.models.enums import Actor, Approval
from app.seed import seed
from tests.conftest import user

T0 = datetime(2026, 12, 6, 9, tzinfo=UTC)
CONFIRM = {
    "data": {
        "name": "adk_request_confirmation",
        "id": "confirm-1",
        "args": {
            "originalFunctionCall": {
                "name": "answer_request",
                "id": "call-2",
                "args": {"request_id": 5.0, "answer_text": "Yes"},
            },
            "toolConfirmation": {"confirmed": False},
        },
    },
    "metadata": {"adk_is_long_running": True, "adk_type": "function_call"},
}


def message(id: str, role: str, *parts: dict[str, Any]) -> dict[str, Any]:
    return {"messageId": id, "role": role, "parts": list(parts)}


def call(name: str, id: str, **args: Any) -> dict[str, Any]:
    return {"data": {"name": name, "id": id, "args": args}, "metadata": {"adk_type": "function_call"}}


def result(name: str, id: str, response: dict[str, Any]) -> dict[str, Any]:
    return {"data": {"name": name, "id": id, "response": response}, "metadata": {"adk_type": "function_response"}}


def task(id: str, minutes: int, state: str, history: list[dict[str, Any]], status_message: dict | None = None) -> Task:
    status: dict[str, Any] = {"state": state, "timestamp": (T0 + timedelta(minutes=minutes)).isoformat()}
    if status_message:
        status["message"] = status_message
    return ParseDict({"id": id, "contextId": "ctx", "status": status, "history": history}, Task())


OFFICE = task(
    "t0",
    0,
    "TASK_STATE_COMPLETED",
    [
        message("o1", "ROLE_USER", {"data": {"type": "document_request", "reason": "The ID photo is unreadable"}}),
        message("o2", "ROLE_AGENT", {"text": "Noted request 5 (document: id_card). I will tell my client."}),
    ],
)
SHOWN = task(
    "t1",
    1,
    "TASK_STATE_COMPLETED",
    [
        message("u1", "ROLE_USER", {"text": "What do you need from me?"}),
        message("a1", "ROLE_AGENT", call("show_my_requests", "call-1")),
        message(
            "a2",
            "ROLE_AGENT",
            result("show_my_requests", "call-1", {"summary": "1 open", "a2ui": [{"version": "1.0"}]}),
        ),
        message("a3", "ROLE_AGENT", {"text": "The office needs a clearer ID photo."}),
    ],
)
PAUSED_HISTORY = [
    message("u2", "ROLE_USER", {"text": "Tell them yes"}),
    message("a4", "ROLE_AGENT", call("answer_request", "call-2", request_id=5.0, answer_text="Yes")),
    message("c1", "ROLE_AGENT", CONFIRM),
    message(
        "a5",
        "ROLE_AGENT",
        result(
            "answer_request", "call-2", {"error": "This tool call requires confirmation, please approve or reject."}
        ),
    ),
]
PAUSED = task("t2", 2, "TASK_STATE_INPUT_REQUIRED", PAUSED_HISTORY, message("c1", "ROLE_AGENT", CONFIRM))
REJECTED_HISTORY = [
    *PAUSED_HISTORY,
    message("c1", "ROLE_AGENT", CONFIRM),  # ADK repeats it
    message("r1", "ROLE_USER", result("adk_request_confirmation", "confirm-1", {"confirmed": False})),
    message("a6", "ROLE_AGENT", result("answer_request", "call-2", {"error": "This tool call is rejected."})),
    message("a7", "ROLE_AGENT", {"text": "I didn't send it."}),
]
REJECTED = task("t2", 3, "TASK_STATE_COMPLETED", REJECTED_HISTORY)


class FakeAgent2:
    def __init__(self, *tasks: Task) -> None:
        self.tasks, self.sent, self.down, self.listed = list(tasks), [], False, []

    async def send(self, client_user_id: int, sent: Message) -> None:
        if self.down:
            raise NotDelivered("Your assistant could not be reached: ConnectError: refused")
        self.sent.append((client_user_id, MessageToDict(sent)))

    async def list(self, client_user_id: int, context: str) -> list[Task]:
        self.listed.append(context)
        if self.down:
            raise NotDelivered("Your assistant could not be reached: ConnectError: refused")
        return list(reversed(self.tasks))  # agent 2 lists newest first


@pytest.fixture
async def agent2(monkeypatch: pytest.MonkeyPatch, db: AsyncSession) -> FakeAgent2:
    """Agent 2 faked at the module seam, with the demo users seeded (CI's database starts empty)."""
    await seed(db)
    fake = FakeAgent2()
    monkeypatch.setattr(client_chat, "send_message", fake.send)
    monkeypatch.setattr(client_chat, "list_tasks", fake.list)
    return fake


async def login(api: AsyncClient, username: str) -> None:
    assert (await api.post("/api/auth/login", json={"username": username})).status_code == 200


def test_the_conversation_reads_the_tasks_oldest_first() -> None:
    chat = client_chat.conversation([PAUSED, SHOWN, OFFICE])
    lines = [(m.role, m.text or (m.tool and f"{m.tool.name}:{m.tool.status}")) for m in chat.messages]
    assert lines == [
        ("office", "The ID photo is unreadable"),
        ("assistant", "Noted request 5 (document: id_card). I will tell my client."),
        ("client", "What do you need from me?"),
        ("assistant", "show_my_requests:done"),
        ("assistant", "The office needs a clearer ID photo."),
        ("client", "Tell them yes"),
        ("assistant", "answer_request:waiting"),
    ]
    assert chat.messages[3].a2ui == [{"version": "1.0"}]
    assert chat.pending is not None
    assert (chat.pending.task_id, chat.pending.call_id, chat.pending.tool) == ("t2", "confirm-1", "answer_request")
    assert chat.pending.args == {"request_id": 5.0, "answer_text": "Yes"}


def test_a_rejected_step_shows_as_rejected_and_nothing_waits() -> None:
    chat = client_chat.conversation([REJECTED])
    assert [m.tool.status for m in chat.messages if m.tool] == ["rejected"]
    assert chat.messages[-1].text == "I didn't send it." and chat.pending is None
    assert len(chat.messages) == 3  # the repeated confirmation and the client's own answer are not lines


async def test_the_client_chats_as_themselves(api: AsyncClient, db: AsyncSession, agent2: FakeAgent2) -> None:
    agent2.tasks = [OFFICE, SHOWN]
    await login(api, "seller")
    seller = await user(db, "seller")
    earlier = await db.scalar(select(func.max(AgentAction.id))) or 0  # the dev database may hold demo rows

    response = await api.post("/api/my-assistant/messages", json={"text": "What do you need from me?"})

    assert response.status_code == 200, response.text
    assert response.json()["messages"][0]["role"] == "office"
    [(client_id, sent)] = agent2.sent
    assert client_id == seller.id and sent["contextId"] == context_id(seller.id)
    assert sent["parts"] == [{"text": "What do you need from me?"}]
    [row] = await db.scalars(
        select(AgentAction).where(
            AgentAction.id > earlier,
            AgentAction.tool == "chat_message",
            AgentAction.on_behalf_of_user_id == seller.id,
        )
    )
    assert row.actor == Actor.CLIENT_ASSISTANT and row.error is None


@pytest.mark.parametrize("confirmed", [True, False])
async def test_the_client_decides_the_paused_step(
    api: AsyncClient, db: AsyncSession, agent2: FakeAgent2, confirmed: bool
) -> None:
    agent2.tasks = [REJECTED]
    await login(api, "seller")
    body = {"task_id": "t2", "call_id": "confirm-1", "confirmed": confirmed}

    assert (await api.post("/api/my-assistant/confirmations", json=body)).status_code == 200

    [(_, sent)] = agent2.sent
    assert sent["taskId"] == "t2"
    assert sent["parts"] == [
        {
            "data": {"id": "confirm-1", "name": "adk_request_confirmation", "response": {"confirmed": confirmed}},
            "metadata": {"adk_type": "function_response"},
        }
    ]
    row = await db.scalar(
        select(AgentAction).where(AgentAction.tool == "chat_confirmation").order_by(AgentAction.id.desc())
    )
    assert row is not None and row.approval == (Approval.APPROVED if confirmed else Approval.REJECTED)


async def test_the_notary_has_no_assistant_here(api: AsyncClient, agent2: FakeAgent2) -> None:
    await login(api, "notary")
    assert (await api.get("/api/my-assistant/messages")).status_code == 403
    assert agent2.sent == []


async def test_without_login_nothing_is_relayed(api: AsyncClient, agent2: FakeAgent2) -> None:
    assert (await api.post("/api/my-assistant/messages", json={"text": "hi"})).status_code == 401
    assert agent2.sent == []


async def test_an_unreachable_assistant_is_reported_and_logged(
    api: AsyncClient, db: AsyncSession, agent2: FakeAgent2, case: CaseFile
) -> None:
    agent2.down = True
    await login(api, "buyer")

    response = await api.get("/api/my-assistant/messages")

    assert response.status_code == 502 and "could not be reached" in response.json()["detail"]
    row = await db.scalar(select(AgentAction).where(AgentAction.tool == "chat_history").order_by(AgentAction.id.desc()))
    assert row is not None and "could not be reached" in (row.error or "")


async def test_without_the_service_token_the_real_relay_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "agent2_service_token", None)
    with pytest.raises(NotDelivered, match="AGENT2_SERVICE_TOKEN"):
        await client_chat._tasks(1, context_id(1))


def started(task_: Task, minutes: int) -> Task:
    """The task as the backend sent it: its first message stamped with when it began."""
    stamped = Task()
    stamped.CopyFrom(task_)
    stamped.history[0].metadata.update({client_chat.SENT_AT: (T0 + timedelta(minutes=minutes)).isoformat()})
    return stamped


def test_a_confirmation_still_waits_after_a_newer_office_message() -> None:
    later_office = task(
        "t3", 5, "TASK_STATE_COMPLETED", [message("o9", "ROLE_USER", {"data": {"reason": "Bring the deed"}})]
    )
    chat = client_chat.conversation([later_office, PAUSED])
    assert chat.pending is not None and chat.pending.task_id == "t2"


def test_a_resumed_task_stays_where_it_began() -> None:
    resumed = started(task("t2", 10, "TASK_STATE_COMPLETED", REJECTED_HISTORY), minutes=2)  # decided at minute 10
    office = task("t3", 5, "TASK_STATE_COMPLETED", [message("o9", "ROLE_USER", {"data": {"reason": "Bring the deed"}})])
    texts = [m.text for m in client_chat.conversation([office, resumed]).messages if m.text]
    assert texts == ["Tell them yes", "I didn't send it.", "Bring the deed"]


async def test_what_the_client_sends_is_stamped(agent2: FakeAgent2, db: AsyncSession) -> None:
    seller = await user(db, "seller")
    await client_chat.say(seller.id, "hi")
    [(_, sent)] = agent2.sent
    assert datetime.fromisoformat(sent["metadata"][client_chat.SENT_AT]).tzinfo is not None


@pytest.mark.parametrize(
    "answer",
    [lambda _: (_ for _ in ()).throw(httpx.ConnectError("refused")), lambda _: httpx.Response(500, text="boom")],
    ids=["down", "error"],
)
async def test_the_real_relay_reports_an_unreachable_assistant(monkeypatch: pytest.MonkeyPatch, answer: Any) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "agent2_service_token", SecretStr("token"))
    monkeypatch.setattr(client_chat, "transport", httpx.MockTransport(answer))
    with pytest.raises(NotDelivered, match="could not be reached"):
        await client_chat._tasks(1, context_id(1))


async def test_a_failed_turn_says_what_agent_2_said(monkeypatch: pytest.MonkeyPatch) -> None:
    from a2a.types import StreamResponse

    from app.config import settings

    failed = task(
        "t9",
        0,
        "TASK_STATE_FAILED",
        [],
        message("f1", "ROLE_AGENT", {"text": "Agent execution failed. [error_id=abc]"}),
    )

    class FailingClient:
        async def send_message(self, _request: Any) -> Any:
            yield StreamResponse(task=failed)

    async def connect(*_args: Any) -> FailingClient:
        return FailingClient()

    monkeypatch.setattr(settings, "agent2_service_token", SecretStr("token"))
    monkeypatch.setattr(client_chat, "create_client", connect)
    with pytest.raises(NotDelivered, match=r"turn failed: Agent execution failed. \[error_id=abc\]"):
        await client_chat._send(1, Message(message_id="m", parts=[]))


async def test_a_new_chat_is_its_own_context_of_the_same_client(
    api: AsyncClient, db: AsyncSession, agent2: FakeAgent2
) -> None:
    await login(api, "seller")
    seller = await user(db, "seller")

    assert (
        await api.post("/api/my-assistant/messages", params={"chat": "c-1"}, json={"text": "hi"})
    ).status_code == 200
    assert (await api.get("/api/my-assistant/messages")).status_code == 200

    new_chat = client_chat.chat_context(seller.id, "c-1")
    [(_, sent)] = agent2.sent
    assert sent["contextId"] == new_chat != context_id(seller.id)
    assert agent2.listed == [new_chat, context_id(seller.id)]
    buyer = await user(db, "buyer")
    assert client_chat.chat_context(buyer.id, "c-1") != new_chat  # the same chat id never reaches another client
    assert (await api.get("/api/my-assistant/messages", params={"chat": "../x"})).status_code == 422
