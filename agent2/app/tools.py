"""The client assistant's tools: thin calls to the backend's /api/assistant endpoints, which apply the permission
policy and the client's case scope (TEAM_PLAN 3.3 rule 1).

Who the client is comes from the ADK session's user id, which the A2A server sets from the authenticated caller
(app/auth.py), never from a model argument. A failed call returns {"error": ...} to the model, never a success.
"""

from typing import Any

import httpx
from google.adk.tools import FunctionTool, ToolContext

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


TOOLS = [my_requests, my_checklist, FunctionTool(answer_request, require_confirmation=True)]
