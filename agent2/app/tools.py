"""The client assistant's tools: thin calls to the backend's /api/assistant endpoints, which apply the permission
policy and the client's case scope (TEAM_PLAN 3.3 rule 1).

Who the client is comes from the ADK session's user id, which the A2A server sets from the authenticated caller
(app/auth.py), never from a model argument. A failed call returns {"error": ...} to the model, never a success.
"""

from datetime import date, timedelta
from typing import Any, Literal

import httpx
from google.adk.tools import FunctionTool, ToolContext

from app import a2ui
from app.config import settings

# Tests swap in an httpx.MockTransport; None means the real network.
transport: httpx.AsyncBaseTransport | None = None


async def _backend(tool_context: ToolContext, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    token = settings.agent2_service_token
    if token is None:
        return {"error": "AGENT2_SERVICE_TOKEN is not set: the assistant can't reach the office"}
    if not tool_context.user_id.isdigit():
        return {"error": "This conversation has no client: the assistant acts only for a logged-in client"}
    headers = {"Authorization": f"Bearer {token.get_secret_value()}", "X-On-Behalf-Of": tool_context.user_id}
    try:
        async with httpx.AsyncClient(base_url=settings.backend_url, transport=transport, timeout=30) as client:
            response = await client.request(method, f"/api/assistant{path}", json=body, headers=headers)
    except httpx.HTTPError as error:
        return {"error": f"The office could not be reached: {type(error).__name__}: {error}"}
    if response.is_error:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        return {"error": f"The office refused ({response.status_code}): {detail}"}
    return response.json()


async def my_requests(tool_context: ToolContext) -> dict[str, Any]:
    """Your client's open requests from the notary's office: a document to upload or a question to answer."""
    found = await _backend(tool_context, "GET", "/requests")
    return found if isinstance(found, dict) else {"requests": found}


async def show_my_requests(tool_context: ToolContext) -> dict[str, Any]:
    """Shows your client their open document requests as cards they can upload from (questions stay in the chat:
    use my_requests and answer_request for those). Use it instead of describing what to upload."""
    found = await _backend(tool_context, "GET", "/requests")
    if isinstance(found, dict):
        return found
    documents = [r for r in found if r["kind"] == "document"]
    summary = f"{len(documents)} document request(s) shown to the client; {len(found) - len(documents)} question(s)"
    if not documents:
        return {"summary": summary}
    surface = tool_context.function_call_id or "my-requests"
    cards = [
        a2ui.upload_request(f"request_{r['id']}", r["id"], r["case_id"], r["doc_type"], r["message"], r["due_at"])
        for r in documents
    ]
    root = a2ui.stack("root", [c["id"] for c in cards])
    return {"summary": summary, "a2ui": [a2ui.create_surface(surface), a2ui.update_components(surface, [root, *cards])]}


SHOWN_SLOTS = 15


async def show_free_slots(
    property_type: Literal["apartment", "house"], tool_context: ToolContext, start_date: str = ""
) -> dict[str, Any]:
    """Shows your client the notary's free one-hour slots for a week from start_date (YYYY-MM-DD; empty means
    today), so they can book an appointment by picking one. Ask whether they sell or buy an apartment or a house
    first. Your client books it themselves from the card; you never book for them."""
    try:
        first = date.fromisoformat(start_date) if start_date else date.today()
    except ValueError:
        return {"error": f"Not a date: {start_date!r} (use YYYY-MM-DD)"}
    found = await _backend(
        tool_context, "GET", f"/slots?start={first.isoformat()}&end={(first + timedelta(days=6)).isoformat()}"
    )
    if isinstance(found, dict):
        return found
    if not found:
        return {"summary": f"No free slots in the week from {first.isoformat()}: try a later week"}
    starts = [slot["start"] for slot in found[:SHOWN_SLOTS]]
    surface = tool_context.function_call_id or "free-slots"
    return {
        "summary": f"Shown {len(starts)} free slots from {starts[0]} to {starts[-1]}; the client picks and books one",
        "a2ui": [
            a2ui.create_surface(surface),
            a2ui.update_components(surface, [a2ui.slot_picker("root", starts, property_type)]),
            a2ui.update_data_model(surface, {"slot": ""}),
        ],
    }


async def my_checklist(tool_context: ToolContext) -> dict[str, Any]:
    """Per case of your client: the documents their side brings, and which are missing, uploaded or expired."""
    found = await _backend(tool_context, "GET", "/checklist")
    return found if isinstance(found, dict) else {"cases": found}


async def answer_request(request_id: int, answer_text: str, tool_context: ToolContext) -> dict[str, Any]:
    """Answers one of your client's requests with a text. Your client is asked to confirm it first; it is sent
    only if they do."""
    # This body runs only after the client confirmed this very call (require_confirmation below), so the backend
    # may record it as approved by the client.
    body = {"answer_text": answer_text, "approved": True}
    return await _backend(tool_context, "POST", f"/requests/{request_id}/answer", body)


TOOLS = [
    my_requests,
    show_my_requests,
    show_free_slots,
    my_checklist,
    FunctionTool(answer_request, require_confirmation=True),
]
