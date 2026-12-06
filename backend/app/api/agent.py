"""The office agent's chat endpoint (AG-UI) and its open approvals. Owner: Vlad."""

from typing import Annotated, Any

from ag_ui_adk import add_adk_fastapi_endpoint
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from google.adk.utils._function_call_names import REQUEST_CONFIRMATION_FUNCTION_CALL_NAME

from app.agent import office_agent
from app.api.deps import NOT_LOGGED_IN, CurrentUser
from app.models import AppUser
from app.models.enums import Role
from app.schemas.document import PendingApproval


async def notary_only(user: CurrentUser) -> AppUser:
    """The office agent works for the notary: anyone else is refused before a run starts."""
    if user.role != Role.NOTARY:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the notary chats with the office agent")
    return user


Notary = Annotated[AppUser, Depends(notary_only)]
NOTARY_ONLY = {**NOT_LOGGED_IN, 403: {"description": "Only the notary"}}
router = APIRouter(tags=["agents"])


@router.get("/agent/approvals", responses=NOTARY_ONLY)
async def pending_approvals(thread_id: str, user: Notary) -> list[PendingApproval]:
    """Paused tool calls in this AG-UI thread, so the UI shows open approvals again after a refresh. Only the
    caller's own thread: another user's thread id finds nothing."""
    session = await office_agent.session_service.get_session(
        app_name=office_agent.APP_NAME, user_id=str(user.id), session_id=thread_id
    )
    pending: dict[str, dict[str, Any]] = {}
    for event in session.events if session else []:
        for call in event.get_function_calls():
            if call.name == REQUEST_CONFIRMATION_FUNCTION_CALL_NAME and call.id:
                pending[call.id] = call.args or {}
        for response in event.get_function_responses():
            pending.pop(response.id or "", None)
    approvals = []
    for call_id, args in pending.items():
        original = args.get("originalFunctionCall") or {}
        approvals.append(
            PendingApproval(call_id=call_id, tool=original.get("name", ""), args=original.get("args") or {})
        )
    return approvals


def mount_agent(app: FastAPI) -> None:
    app.include_router(router, prefix="/api")
    chat = APIRouter(prefix="/api", tags=["agents"])
    add_adk_fastapi_endpoint(
        chat,
        office_agent.agui_agent,
        path="/agent",
        extract_state_from_request=office_agent.state_from_login,
        dependencies=[Depends(notary_only)],
        include_in_schema=False,  # AG-UI is its own protocol; its message schemas are not our REST contract
    )
    app.include_router(chat)
