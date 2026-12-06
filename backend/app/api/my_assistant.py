"""The logged-in seller's or buyer's chat with their own assistant (agent 2), relayed over A2A
(app/agent/client_chat.py). The client is the session's user, never a value from the browser; the notary has no
assistant here (403). Each call is one agent_action row, as the client assistant on the client's behalf. Owner: Vlad.
"""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status

from app.agent import client_chat
from app.agent.assistant_link import NotDelivered
from app.agent.office_run import logged
from app.api.deps import CurrentUser
from app.db import SessionDep
from app.models import AppUser
from app.models.enums import Actor, Approval, Role
from app.schemas.assistant import ChatDecision, ChatText, Conversation

router = APIRouter(prefix="/my-assistant", tags=["client assistant chat"])
RESPONSES: dict[int | str, dict[str, Any]] = {
    403: {"description": "Only a seller or a buyer has an assistant"},
    502: {"description": "The assistant could not be reached or failed; the detail says why"},
}


def _client(user: AppUser) -> AppUser:
    if user.role not in (Role.SELLER, Role.BUYER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a seller or a buyer has an assistant")
    return user


async def _relay(
    db: SessionDep,
    user: AppUser,
    tool: str,
    args: dict[str, Any],
    call: Callable[[], Awaitable[Conversation]],
    approval: Approval = Approval.NOT_NEEDED,
) -> Conversation:
    try:
        return await logged(
            db,
            tool=tool,
            args=args,
            user=user,
            case_id=None,
            call=call,
            summary=lambda c: {"messages": len(c.messages), "pending": c.pending is not None},
            actor=Actor.CLIENT_ASSISTANT,
            approval=approval,
        )
    except NotDelivered as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error


# One of the client's chats with their assistant; none means their main chat, where the office's messages arrive.
Chat = Annotated[str | None, Query(pattern=r"^[A-Za-z0-9-]{1,36}$")]


@router.get("/messages", responses=RESPONSES)
async def conversation(db: SessionDep, user: CurrentUser, chat: Chat = None) -> Conversation:
    """One conversation with the client's assistant, oldest first (the main one includes the office's requests)."""
    client = _client(user)
    return await _relay(db, client, "chat_history", {"chat": chat}, lambda: client_chat.history(client.id, chat))


@router.post("/messages", responses=RESPONSES)
async def say(body: ChatText, db: SessionDep, user: CurrentUser, chat: Chat = None) -> Conversation:
    """Sends the client's message; returns the conversation with the assistant's answer."""
    client = _client(user)
    args = {"text": body.text, "chat": chat}
    return await _relay(db, client, "chat_message", args, lambda: client_chat.say(client.id, body.text, chat))


@router.post("/confirmations", responses=RESPONSES)
async def decide(body: ChatDecision, db: SessionDep, user: CurrentUser, chat: Chat = None) -> Conversation:
    """The client's yes or no for the step their assistant paused on (sending an answer to the office)."""
    client = _client(user)
    return await _relay(
        db,
        client,
        "chat_confirmation",
        {**body.model_dump(), "chat": chat},
        lambda: client_chat.decide(client.id, body.task_id, body.call_id, body.confirmed, chat),
        approval=Approval.APPROVED if body.confirmed else Approval.REJECTED,
    )
