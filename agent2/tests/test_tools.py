"""The assistant's tools call the backend for the session's client only, and an answer goes out only after the
client confirmed it. No real model and no real network: a scripted model and httpx.MockTransport."""

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.utils._function_call_names import REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
from google.genai import types
from pydantic import SecretStr

from app import tools
from app.a2a_server import client_assistant
from app.config import settings
from tests.fake_model import ScriptedModel

TOKEN = "test-service-token"
CLIENT = "2"


@pytest.fixture
def backend(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[httpx.Request]]:
    """The backend's /api/assistant, faked: records every request and answers like the real endpoints."""
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/assistant/requests":
            return httpx.Response(200, json=[{"id": 7, "kind": "clarification", "message": "Are you married?"}])
        if request.url.path == "/api/assistant/requests/7/answer":
            return httpx.Response(200, json={"id": 7, "status": "answered"})
        return httpx.Response(403, json={"detail": "client_assistant may not answer_request: denied"})

    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    monkeypatch.setattr(tools, "transport", httpx.MockTransport(handle))
    yield seen


def context(user_id: str = CLIENT) -> Any:
    return SimpleNamespace(user_id=user_id, function_call_id="c1")


async def test_it_calls_the_backend_as_its_client(backend: list[httpx.Request]) -> None:
    found = await tools.my_requests(context())
    assert found == {"requests": [{"id": 7, "kind": "clarification", "message": "Are you married?"}]}
    [request] = backend
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert request.headers["x-on-behalf-of"] == CLIENT


async def test_a_refusal_or_no_client_is_an_error_never_a_success(
    backend: list[httpx.Request], monkeypatch: pytest.MonkeyPatch
) -> None:
    refused = await tools.answer_request(8, "No", context())
    assert refused == {"error": "The office refused (403): client_assistant may not answer_request: denied"}
    assert "error" in await tools.my_checklist(context("A2A_USER_some-context"))  # an unauthenticated A2A caller
    monkeypatch.setattr(settings, "agent2_service_token", None)
    assert "error" in await tools.my_requests(context())
    assert len(backend) == 1  # only the refused answer reached the backend


async def _run(runner: Runner, session_id: str, message: types.Content) -> list[Any]:
    return [event async for event in runner.run_async(user_id=CLIENT, session_id=session_id, new_message=message)]


@pytest.mark.parametrize("confirmed", [True, False])
async def test_an_answer_waits_for_the_clients_confirmation(backend: list[httpx.Request], confirmed: bool) -> None:
    model = ScriptedModel(script={"answer": ("answer_request", {"request_id": 7, "answer_text": "Not married"})})
    agent = client_assistant(model)
    runner = Runner(app_name=agent.name, agent=agent, session_service=InMemorySessionService())
    session = await runner.session_service.create_session(app_name=agent.name, user_id=CLIENT)

    said = types.Content(role="user", parts=[types.Part(text="Please answer request 7: not married")])
    events = await _run(runner, session.id, said)
    asks = [c for e in events for c in e.get_function_calls() if c.name == REQUEST_CONFIRMATION_FUNCTION_CALL_NAME]
    assert len(asks) == 1 and backend == []  # paused: nothing sent before the client says yes

    reply = types.FunctionResponse(
        id=asks[0].id, name=REQUEST_CONFIRMATION_FUNCTION_CALL_NAME, response={"confirmed": confirmed}
    )
    await _run(runner, session.id, types.Content(role="user", parts=[types.Part(function_response=reply)]))
    if confirmed:
        [request] = backend
        assert request.method == "POST" and request.url.path == "/api/assistant/requests/7/answer"
        assert request.headers["x-on-behalf-of"] == CLIENT
        assert request.content == b'{"answer_text":"Not married","approved":true}'
    else:
        assert backend == []


DOC_REQUEST = {
    "id": 9,
    "case_id": 14,
    "kind": "document",
    "doc_type": "id_card",
    "message": "The photo is unreadable.",
    "due_at": "2026-12-07T09:00:00Z",
}


async def test_open_document_requests_are_shown_as_upload_cards(monkeypatch: pytest.MonkeyPatch) -> None:
    listed = [DOC_REQUEST, {"id": 7, "case_id": 14, "kind": "clarification", "doc_type": None, "message": "Married?"}]
    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    monkeypatch.setattr(tools, "transport", httpx.MockTransport(lambda _: httpx.Response(200, json=listed)))
    model = ScriptedModel(script={"upload": ("show_my_requests", {})})
    agent = client_assistant(model)
    runner = Runner(app_name=agent.name, agent=agent, session_service=InMemorySessionService())
    session = await runner.session_service.create_session(app_name=agent.name, user_id=CLIENT)

    said = types.Content(role="user", parts=[types.Part(text="What must I upload?")])
    events = await _run(runner, session.id, said)

    [call] = [c for e in events for c in e.get_function_calls()]
    [shown] = [r.response for e in events for r in e.get_function_responses()]
    assert shown is not None
    assert shown["summary"] == "1 document request(s) shown to the client; 1 question(s)"
    created, components = shown["a2ui"]
    assert created["createSurface"]["surfaceId"] == call.id  # one surface per tool call
    root, card = components["updateComponents"]["components"]
    assert root == {"id": "root", "component": "Stack", "children": ["request_9"]}
    assert (card["document"], card["reason"], card["dueAt"]) == (
        "id_card",
        "The photo is unreadable.",
        DOC_REQUEST["due_at"],
    )
    assert card["onUpload"] == {
        "event": {"name": "upload", "context": {"request_id": 9, "case_id": 14, "doc_type": "id_card"}}
    }


async def test_no_document_requests_means_no_cards(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    monkeypatch.setattr(tools, "transport", httpx.MockTransport(lambda _: httpx.Response(200, json=[])))
    shown = await tools.show_my_requests(context())
    assert shown == {"summary": "0 document request(s) shown to the client; 0 question(s)"}


async def test_a_failed_listing_shows_the_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agent2_service_token", None)
    shown = await tools.show_my_requests(context())
    assert "error" in shown and "a2ui" not in shown


async def test_free_slots_are_shown_as_a_picker_the_client_books_from(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    free = [{"start": f"2026-12-0{d}T09:00:00+02:00", "end": f"2026-12-0{d}T10:00:00+02:00"} for d in (7, 8)]

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=free)

    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    monkeypatch.setattr(tools, "transport", httpx.MockTransport(handle))

    shown = await tools.show_free_slots("apartment", context(), start_date="2026-12-07")

    [request] = seen
    assert request.url.path == "/api/assistant/slots" and request.headers["x-on-behalf-of"] == CLIENT
    assert dict(request.url.params) == {"start": "2026-12-07", "end": "2026-12-13"}
    created, components, data = shown["a2ui"]
    assert created["createSurface"]["surfaceId"] == "c1"
    [picker] = components["updateComponents"]["components"]
    assert picker["id"] == "root" and picker["slots"] == [s["start"] for s in free]
    assert picker["onPick"] == {
        "event": {"name": "book", "context": {"slot": {"@path": "/slot"}, "property_type": "apartment"}}
    }
    assert data["updateDataModel"]["value"] == {"slot": ""}


async def test_no_free_slots_or_a_bad_date_is_said_plainly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    monkeypatch.setattr(tools, "transport", httpx.MockTransport(lambda _: httpx.Response(200, json=[])))
    none = await tools.show_free_slots("house", context(), start_date="2026-12-07")
    assert "a2ui" not in none and none["summary"].startswith("No free slots")
    assert "error" in await tools.show_free_slots("house", context(), start_date="next week")
