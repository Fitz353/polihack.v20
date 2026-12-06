"""The client's chat with their assistant (agent 2), relayed by the backend over A2A (product.md 2, TEAM_PLAN 3.3).

The browser talks only to the backend; the backend calls agent 2 with the service token and the logged-in client's
id (the same headers and per-client A2A context as the office's messages, app/agent/assistant_link.py), so the
client is never chosen by the browser or the model, and the office's requests are in the same conversation.

Shapes come from agent 2 as it runs behind ADK's to_a2a (a2a-sdk 1.4, google-adk 2.16, checked against the running
agent): each turn is one task, the conversation is every task of the client's context; tool calls and results are
DataParts tagged `adk_type`; a tool that needs the client's OK ends its task `input_required` with an
`adk_request_confirmation` call, answered by a function_response DataPart on the same task.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx
from a2a.client import ClientConfig, create_client
from a2a.types import ListTasksRequest, Message, Part, Role, SendMessageRequest, Task, TaskState
from a2a.utils.errors import A2AError
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Struct, Value

from app.agent.assistant_link import NotDelivered, context_id
from app.config import settings
from app.schemas.assistant import ChatMessage, ChatTool, Conversation, PendingConfirmation

CONFIRMATION = "adk_request_confirmation"
AWAITING = "requires confirmation"  # ADK's result for a paused call, until the client decides
REJECTED = "rejected"
DATA = "adk_type"
SENT_AT = "notarly_sent_at"  # metadata on what the backend sends: when the task began (A2A tasks keep no start time)

# Tests swap in an httpx.MockTransport; None means the real network.
transport: httpx.AsyncBaseTransport | None = None


def _headers(client_user_id: int) -> dict[str, str]:
    token = settings.agent2_service_token
    if token is None:
        raise NotDelivered("AGENT2_SERVICE_TOKEN is not set, so your assistant can't be reached")
    return {"Authorization": f"Bearer {token.get_secret_value()}", "X-On-Behalf-Of": str(client_user_id)}


async def _a2a(client_user_id: int, use: Callable[[Any], Awaitable[Any]]) -> Any:
    try:
        async with httpx.AsyncClient(headers=_headers(client_user_id), timeout=120, transport=transport) as http:
            client = await create_client(settings.agent2_url, ClientConfig(httpx_client=http, streaming=False))
            return await use(client)
    except (httpx.HTTPError, A2AError) as error:  # a2a-sdk wraps network and HTTP errors in its own
        raise NotDelivered(f"Your assistant could not be reached: {type(error).__name__}: {error}") from error


async def _send(client_user_id: int, message: Message) -> None:
    async def send(client: Any) -> None:
        responses = [r async for r in client.send_message(SendMessageRequest(message=message))]
        if not responses or not responses[-1].HasField("task"):
            raise NotDelivered("Your assistant answered without a task")
        status = responses[-1].task.status
        if status.state == TaskState.TASK_STATE_FAILED:
            # Agent 2 sends only a summary and an error id (the full error is in its log, under that id).
            said = " ".join(p.text for p in status.message.parts if p.text)
            raise NotDelivered(f"Your assistant's turn failed: {said or 'no reason given'}")

    await _a2a(client_user_id, send)


def chat_context(client_user_id: int, chat: str | None) -> str:
    """The A2A context of one of the client's chats. No chat: their main one, where the office's messages arrive
    (assistant_link.context_id). A new chat is a fresh context, so agent 2 starts it with no memory. The id is
    derived from the logged-in client, so a chat id from the browser never reaches another client's context."""
    if not chat:
        return context_id(client_user_id)
    return str(uuid5(NAMESPACE_URL, f"notarly:client:{client_user_id}:chat:{chat}"))


async def _tasks(client_user_id: int, context: str) -> list[Task]:
    async def listed(client: Any) -> list[Task]:
        request = ListTasksRequest(context_id=context, history_length=200, page_size=100)
        return list((await client.list_tasks(request)).tasks)

    return await _a2a(client_user_id, listed)


# Tests swap these for fakes: no real network.
send_message: Callable[[int, Message], Awaitable[None]] = _send
list_tasks: Callable[[int, str], Awaitable[list[Task]]] = _tasks


def _office_text(data: dict[str, Any]) -> str:
    """A message the office's agent sent (app/a2a_messages.py), as one line."""
    return str(data.get("reason") or data.get("question") or data.get("type", "message from the office"))


def _began(task: Task) -> datetime:
    """When the task began: the stamp on its first message, when the backend sent it; else its last update (an office
    message, which completes at once). Its last update alone would move a task the client resumed later below newer
    ones."""
    first = task.history[0] if task.history else None
    stamp = first.metadata.fields.get(SENT_AT) if first is not None and first.HasField("metadata") else None
    if stamp is not None and stamp.string_value:
        return datetime.fromisoformat(stamp.string_value)
    return task.status.timestamp.ToDatetime(tzinfo=UTC)


def conversation(tasks: list[Task]) -> Conversation:
    """The client's conversation, oldest first, from the tasks of their context."""
    ordered = sorted(tasks, key=_began)
    messages: list[ChatMessage] = []
    tools: dict[str, ChatMessage] = {}
    seen: set[str] = set()
    for task in ordered:
        for message in task.history:
            if message.message_id in seen:  # ADK repeats the confirmation's status message in the history
                continue
            seen.add(message.message_id)
            for index, part in enumerate(message.parts):
                _add(messages, tools, f"{message.message_id}:{index}", message.role, MessageToDict(part))
    pending = None
    # The newest task still waiting for the client: an office message may have come in after it.
    waiting = [t for t in ordered if t.status.state == TaskState.TASK_STATE_INPUT_REQUIRED]
    last = waiting[-1] if waiting else None
    if last is not None:
        for part in last.status.message.parts:
            data = MessageToDict(part).get("data", {})
            if data.get("name") == CONFIRMATION:
                original = data.get("args", {}).get("originalFunctionCall", {})
                pending = PendingConfirmation(
                    task_id=last.id, call_id=data["id"], tool=original.get("name", ""), args=original.get("args", {})
                )
    return Conversation(messages=messages, pending=pending)


def _add(messages: list[ChatMessage], tools: dict[str, ChatMessage], id: str, role: int, part: dict[str, Any]) -> None:
    kind = part.get("metadata", {}).get(DATA)
    data = part.get("data")
    if "text" in part:
        speaker = "client" if role == Role.ROLE_USER else "assistant"
        messages.append(ChatMessage(id=id, role=speaker, text=part["text"]))
    elif isinstance(data, dict) and kind is None and role == Role.ROLE_USER:
        messages.append(ChatMessage(id=id, role="office", text=_office_text(data)))
    elif isinstance(data, dict) and data.get("name") != CONFIRMATION and kind == "function_call":
        tool = ChatMessage(id=id, role="assistant", tool=ChatTool(name=data.get("name", ""), status="running"))
        tools[data.get("id", id)] = tool
        messages.append(tool)
    elif isinstance(data, dict) and data.get("name") != CONFIRMATION and kind == "function_response":
        tool = tools.get(data.get("id", ""))
        if tool is None or tool.tool is None:
            return
        response = data.get("response", {})
        error = response.get("error") if isinstance(response, dict) else None
        if isinstance(error, str) and AWAITING in error:
            tool.tool.status = "waiting"
        elif isinstance(error, str) and REJECTED in error:
            tool.tool.status = "rejected"
        elif error is not None:
            tool.tool.status, tool.tool.error = "error", str(error)
        else:
            tool.tool.status = "done"
            a2ui = response.get("a2ui") if isinstance(response, dict) else None
            tool.a2ui = a2ui if isinstance(a2ui, list) and a2ui else None
    # The client's own confirmation answer is not a line of its own: the tool's status shows it.


async def history(client_user_id: int, chat: str | None = None) -> Conversation:
    return conversation(await list_tasks(client_user_id, chat_context(client_user_id, chat)))


def _stamp() -> Struct:
    return ParseDict({SENT_AT: datetime.now(UTC).isoformat()}, Struct())


async def say(client_user_id: int, text: str, chat: str | None = None) -> Conversation:
    message = Message(
        role=Role.ROLE_USER,
        message_id=uuid.uuid4().hex,
        context_id=chat_context(client_user_id, chat),
        metadata=_stamp(),
        parts=[Part(text=text)],
    )
    await send_message(client_user_id, message)
    return await history(client_user_id, chat)


async def decide(
    client_user_id: int, task_id: str, call_id: str, confirmed: bool, chat: str | None = None
) -> Conversation:
    """The client's OK (or no) for the tool call their assistant paused on; agent 2 runs it only on an OK."""
    answer = {"id": call_id, "name": CONFIRMATION, "response": {"confirmed": confirmed}}
    message = Message(
        role=Role.ROLE_USER,
        message_id=uuid.uuid4().hex,
        context_id=chat_context(client_user_id, chat),
        metadata=_stamp(),
        task_id=task_id,
        parts=[Part(data=ParseDict(answer, Value()), metadata=ParseDict({DATA: "function_response"}, Struct()))],
    )
    await send_message(client_user_id, message)
    return await history(client_user_id, chat)
