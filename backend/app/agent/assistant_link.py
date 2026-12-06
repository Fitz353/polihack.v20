"""The office agent tells a client's assistant (agent 2) about a new request, over A2A (product.md 3, step 5).

One A2A message per request, from the shared union (app/a2a_messages.py), as a DataPart. The call carries the
service token and the client it is for (agent 2's app/auth.py); every message for one client goes to the same A2A
context (`context_id`), so the client's assistant has them all in one conversation. A failure raises: the
office agent's tool logs it and tells the model, and never reports a notification that didn't happen.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

import httpx
from a2a.client import ClientConfig, create_client
from a2a.types import Message, Part, Role, SendMessageRequest, TaskState
from google.protobuf.json_format import ParseDict
from google.protobuf.struct_pb2 import Value
from sqlalchemy.ext.asyncio import AsyncSession

from app.a2a_messages import A2AMessage, ClarificationRequest, DocumentRequest
from app.config import settings
from app.models import DocRequest
from app.models.enums import PartyRole, RequestKind

DELIVERED = {TaskState.TASK_STATE_COMPLETED, TaskState.TASK_STATE_WORKING, TaskState.TASK_STATE_SUBMITTED}


class NotDelivered(RuntimeError):
    """Agent 2 did not take the message; the text says why."""


def context_id(client_user_id: int) -> str:
    """The same UUID for one client every time (agent 2 stores context ids as 36-character UUIDs)."""
    return str(uuid5(NAMESPACE_URL, f"notarly:client:{client_user_id}"))


async def send_over_a2a(client_user_id: int, message: A2AMessage) -> str:
    """Sends one message to agent 2 for this client; returns the A2A task state it ended in."""
    token = settings.agent2_service_token
    if token is None:
        raise NotDelivered("AGENT2_SERVICE_TOKEN is not set, so the client assistant can't be reached")
    headers = {"Authorization": f"Bearer {token.get_secret_value()}", "X-On-Behalf-Of": str(client_user_id)}
    request = SendMessageRequest(
        message=Message(
            role=Role.ROLE_USER,
            message_id=message.message_id,
            context_id=context_id(client_user_id),
            parts=[Part(data=ParseDict(message.model_dump(mode="json"), Value()))],
        )
    )
    async with httpx.AsyncClient(headers=headers, timeout=60) as http:
        client = await create_client(settings.agent2_url, ClientConfig(httpx_client=http, streaming=False))
        responses = [response async for response in client.send_message(request)]
    if not responses or not responses[-1].HasField("task"):
        raise NotDelivered("The client assistant answered without a task")
    state = responses[-1].task.status.state
    if state not in DELIVERED:
        raise NotDelivered(f"The client assistant's task ended as {TaskState.Name(state)}")
    return TaskState.Name(state)


# Tests swap this for a fake: no real network.
send: Callable[[int, A2AMessage], Awaitable[str]] = send_over_a2a


async def notify_request(db: AsyncSession, request_id: int, party: PartyRole) -> str:
    """The A2A message for a request the office just created, sent to its addressee's assistant."""
    row = await db.get(DocRequest, request_id)
    if row is None:
        raise LookupError(f"Request {request_id} not found")
    now = datetime.now(UTC)
    message: A2AMessage
    if row.kind == RequestKind.DOCUMENT and row.doc_type is not None:
        message = DocumentRequest(
            sent_at=now,
            case_id=row.case_id,
            request_id=row.id,
            doc_type=row.doc_type.value,
            party=party.value,
            reason=row.message,
            due_at=row.due_at,
        )
    else:
        message = ClarificationRequest(sent_at=now, case_id=row.case_id, request_id=row.id, question=row.message)
    return await send(row.to_user_id, message)
