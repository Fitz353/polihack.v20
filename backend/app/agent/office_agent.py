"""The office agent's chat with the notary, served over AG-UI at /api/agent (product.md 5, TEAM_PLAN 3.3).

Who is asking comes from the login cookie: on every run the endpoint writes the user id into the session state
(`state_from_login`), over anything the client sent, so the model or the client can never choose it. Tools are
thin wrappers over the services (which apply the policy and the case scoping), and each call is one agent_action
row. A failed tool returns its error to the model, never a success (CLAUDE.md rule 6).
"""

import os
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any, cast

from ag_ui.core import RunAgentInput
from ag_ui_adk import ADKAgent
from fastapi import Request
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.sessions import DatabaseSessionService
from google.adk.tools import FunctionTool, ToolContext
from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import assistant_link, views
from app.agent.office_run import logged
from app.api.deps import SESSION_USER_ID
from app.config import settings
from app.db import SessionLocal, engine
from app.models import AppUser, CaseFile, Document
from app.models.enums import Actor, Approval, DocType, PartyRole, RequestKind
from app.schemas.document import DocRequestCreate, DraftBlocked
from app.services import cases, checks, drafts, fields, reading, requests

APP_NAME = "notarly_office"
# Two tries, then the model's real error reaches the chat: the default retries an overloaded model (503) with growing
# waits, which looks like a run that hangs for minutes.
RETRIES = types.HttpRetryOptions(initial_delay=1, attempts=2)
# A model call that never answers ends with a timeout error in the chat after a minute, not a turn that spins forever.
CALL_LIMIT = types.GenerateContentConfig(http_options=types.HttpOptions(timeout=60_000))
USER_KEY = "notarly_user_id"  # set by the server from the login on every run, over anything the client sends
OFFICE = Actor.OFFICE_AGENT

# Each tool call opens its own database session. Tests point this at their rolled-back session.
open_session: Callable[[], Any] = SessionLocal


async def _call(
    ctx: ToolContext,
    tool: str,
    args: dict[str, Any],
    case_id: int | None,
    run: Callable[[AsyncSession, AppUser], Awaitable[Any]],
    summary: Callable[[Any], dict[str, Any]],
    document_id: int | None = None,
    approval: Approval = Approval.NOT_NEEDED,
) -> dict[str, Any]:
    user_id = ctx.state.get(USER_KEY)
    async with open_session() as db:
        user = await db.get(AppUser, int(user_id)) if user_id is not None else None
        if user is None:
            return {"error": "No logged-in user for this chat"}
        if document_id is not None:  # link the action to the document's case, so the notary sees it
            document = await db.get(Document, document_id)
            case_id = document.case_id if document else None
        if case_id is not None and await db.get(CaseFile, case_id) is None:
            case_id = None  # a case id from the model that doesn't exist: logged in args, not linked
        try:
            result = await logged(
                db,
                tool=tool,
                args=args,
                user=user,
                case_id=case_id,
                call=lambda: run(db, user),
                summary=summary,
                thread_id=ctx.session.id,
                approval=approval,
            )
        except Exception as error:
            return {"error": f"{type(error).__name__}: {error}"}
    return summary(result)


def _statuses(results: list[Any]) -> dict[str, Any]:
    return {"checks": {r.check_key: {"status": r.status, "details": r.details} for r in results}}


async def run_checks(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """Runs the 7 checks on a case's current documents and returns each result."""
    return await _call(
        tool_context,
        "run_checks",
        {"case_id": case_id},
        case_id,
        lambda db, user: checks.run_checks(db, actor=OFFICE, user=user, case_id=case_id),
        _statuses,
    )


async def list_checks(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """The stored check results of a case, without running them again."""
    return await _call(
        tool_context,
        "list_checks",
        {"case_id": case_id},
        case_id,
        lambda db, user: checks.list_checks(db, actor=OFFICE, user=user, case_id=case_id),
        _statuses,
    )


async def document_fields(document_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """The values read from one document, each with its page and quote."""
    return await _call(
        tool_context,
        "document_fields",
        {"document_id": document_id},
        None,
        lambda db, user: reading.document_fields(db, actor=OFFICE, user=user, document_id=document_id),
        lambda fields: {"fields": [f.model_dump(include={"field_key", "value", "page", "quote"}) for f in fields]},
        document_id=document_id,
    )


async def agent_activity(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """What the agents did on a case, newest first."""
    return await _call(
        tool_context,
        "agent_activity",
        {"case_id": case_id},
        case_id,
        lambda db, user: reading.list_agent_actions(db, user=user, case_id=case_id),
        lambda actions: {
            "actions": [a.model_dump(mode="json", include={"tool", "args", "result", "error"}) for a in actions[:20]]
        },
    )


async def _case_view(db: AsyncSession, user: AppUser, case_id: int) -> tuple[list[Any], list[Any]]:
    """The case form and the documents it was read from (names, page links), both through the policy."""
    form = await fields.list_fields(db, actor=OFFICE, user=user, case_id=case_id)
    documents = await cases.list_documents(db, actor=OFFICE, user=user, case_id=case_id)
    return form, documents


async def show_case_form(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """Shows the notary the case form in the chat: a button to confirm every clean field at once, and a card for
    each field to review (a conflict, one source only, out of date). Only the notary confirms."""
    surface = tool_context.function_call_id or f"case-form-{case_id}"
    return await _call(
        tool_context,
        "show_case_form",
        {"case_id": case_id},
        case_id,
        lambda db, user: _case_view(db, user, case_id),
        lambda view: views.case_form(surface, case_id, *view),
    )


async def show_conflicts(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """Shows the notary each field whose documents disagree (e.g. the area), side by side with page and quote,
    so they pick the right value or ask for the document again."""
    surface = tool_context.function_call_id or f"conflicts-{case_id}"
    return await _call(
        tool_context,
        "show_conflicts",
        {"case_id": case_id},
        case_id,
        lambda db, user: _case_view(db, user, case_id),
        lambda view: views.conflicts(surface, *view),
    )


async def _comparison(db: AsyncSession, user: AppUser, case_id: int) -> dict[str, Any]:
    form = await fields.list_fields(db, actor=OFFICE, user=user, case_id=case_id)
    disagree = [f.field_key for f in form if views.differing(f) is not None]
    return {
        "summary": f"Opened the document comparison app (MCP App) for case {case_id}: {len(disagree)} field(s) "
        f"disagree ({', '.join(disagree) or 'none'}). It shows each side with its page and quote.",
        # The chat calls this MCP tool itself (as the logged-in notary) and renders the app it names.
        "mcp_app": {"tool": "compare_documents", "arguments": {"case_id": case_id}},
    }


async def open_document_comparison(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """Opens the document comparison app in the chat (an MCP App): each field of the case whose documents disagree,
    both readings side by side with page and quote, confirmed or not. Use it when the notary wants to compare the
    documents or see a conflict in detail; to pick a value, use show_conflicts."""
    return await _call(
        tool_context,
        "open_document_comparison",
        {"case_id": case_id},
        case_id,
        lambda db, user: _comparison(db, user, case_id),
        lambda found: found,
    )


async def list_upcoming_cases(tool_context: ToolContext) -> dict[str, Any]:
    """The notary's cases, soonest appointment first, each with its one-line reason (what blocks it, or Ready)."""
    return await _call(
        tool_context,
        "list_upcoming_cases",
        {},
        None,
        lambda db, user: cases.list_cases(db, user=user),
        lambda found: {
            "cases": [c.model_dump(mode="json", include={"id", "number", "appointment_at", "reason"}) for c in found]
        },
    )


async def create_request(
    case_id: int, party: str, kind: str, message: str, tool_context: ToolContext, doc_type: str | None = None
) -> dict[str, Any]:
    """Asks the seller or the buyer of a case for a document or a clarification; it shows in their app, and their
    assistant is told over A2A (assistant_notified; if false, notify_error says why: tell the notary).
    party: "seller" or "buyer". kind: "document" (then doc_type, e.g. "id_card") or "clarification"."""
    args = {"case_id": case_id, "party": party, "kind": kind, "doc_type": doc_type, "message": message}

    async def run(db: AsyncSession, user: AppUser) -> Any:
        try:
            body = DocRequestCreate(
                to_user_id=await requests.party_user_id(db, case_id, PartyRole(party)),
                kind=RequestKind(kind),
                doc_type=DocType(doc_type) if doc_type else None,
                message=message,
            )
        except ValueError as error:  # an unknown party, kind or document type from the model
            raise requests.RequestRejected(str(error)) from error
        return await requests.create_request(db, actor=OFFICE, user=user, case_id=case_id, body=body)

    # Runs only after the notary approved it in the chat (TOOLS below); the row says so.
    created = await _call(
        tool_context,
        "create_request",
        args,
        case_id,
        run,
        lambda r: {"request_id": r.id, "status": r.status},
        approval=Approval.APPROVED,
    )
    if "error" in created:
        return created
    # The request is stored either way; the client's assistant hears about it over A2A, or the model is told why not.
    request_id = created["request_id"]
    notified = await _call(
        tool_context,
        "notify_assistant",
        {"request_id": request_id},
        case_id,
        lambda db, _user: assistant_link.notify_request(db, request_id, PartyRole(party)),
        lambda state: {"a2a_task_state": state},
    )
    if "error" in notified:
        return {**created, "assistant_notified": False, "notify_error": notified["error"]}
    return {**created, "assistant_notified": True}


async def generate_draft(case_id: int, tool_context: ToolContext) -> dict[str, Any]:
    """Generates the contract draft from confirmed data. If something isn't confirmed yet it returns what is missing:
    tell the notary, never fill it in yourself."""

    async def run(db: AsyncSession, user: AppUser) -> Any:
        try:
            return await drafts.generate(db, actor=OFFICE, user=user, case_id=case_id)
        except drafts.NotReady as error:
            return error.blocked

    def summary(result: Any) -> dict[str, Any]:
        if isinstance(result, DraftBlocked):
            return {"not_ready": result.model_dump()}
        return {"draft_id": result.id, "version": result.version, "status": result.status}

    return await _call(tool_context, "generate_draft", {"case_id": case_id}, case_id, run, summary)


INSTRUCTION = """You are the office agent of a Romanian notary's office. You prepare apartment-sale case files.
Work only through your tools and report what they return. Never claim a result a tool didn't return; if a tool
returns an error, say so plainly. You never confirm data, decide legal questions (spouse consent, mortgage) or
approve drafts: point the notary to do it. A request to a client waits for the notary's approval in the chat:
if it is rejected, say it was not sent. To show the case form or a conflict, call show_case_form or show_conflicts;
to compare the documents in detail, open_document_comparison (an app). The notary sees it in the chat, so
don't repeat its contents, just say what to look at. Be short, in plain text
without Markdown."""


async def ask_the_notary(
    case_id: int, party: str, kind: str, message: str, tool_context: ToolContext, doc_type: str | None = None
) -> bool:
    """create_request always needs the notary's approval. ADK asks this again when the answer comes back: a
    rejection never runs the tool, so its agent_action row is written here."""
    confirmation = tool_context.tool_confirmation
    if confirmation is not None and not confirmation.confirmed:
        args = {"case_id": case_id, "party": party, "kind": kind, "doc_type": doc_type, "message": message}

        async def rejected(_db: AsyncSession, _user: AppUser) -> dict[str, Any]:
            return {"sent": False}

        await _call(tool_context, "create_request", args, case_id, rejected, lambda r: r, approval=Approval.REJECTED)
    return True


# A request reaches the client (their portal and their assistant), so the notary approves its exact text first.
TOOLS = [
    run_checks,
    list_checks,
    document_fields,
    agent_activity,
    show_case_form,
    show_conflicts,
    open_document_comparison,
    list_upcoming_cases,
    # ADK awaits an async callable here (FunctionTool._invoke_callable); its type hint only names sync ones.
    FunctionTool(create_request, require_confirmation=cast(Callable[..., bool], ask_the_notary)),
    generate_draft,
]


class MissingKeyModel(BaseLlm):
    """Used when GOOGLE_API_KEY is not set: every run fails with a clear error instead of a made-up answer."""

    model: str = "missing-key"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        raise RuntimeError("No model key: set GOOGLE_API_KEY in .env to chat with the office agent")
        yield  # pragma: no cover (makes this an async generator)


def default_model() -> BaseLlm | str:
    if settings.google_api_key is None:
        return MissingKeyModel()
    # ADK's Gemini client reads the key from the environment.
    os.environ.setdefault("GOOGLE_API_KEY", settings.google_api_key.get_secret_value())
    return Gemini(model=settings.gemini_model, retry_options=RETRIES)


def build_office_agent(model: BaseLlm | str, tools: list[Any] | None = None) -> LlmAgent:
    return LlmAgent(
        name="office_agent",
        model=model,
        instruction=INSTRUCTION,
        tools=list(tools or TOOLS),
        generate_content_config=CALL_LIMIT,
    )


def user_id_from_state(run_input: RunAgentInput) -> str:
    state = run_input.state if isinstance(run_input.state, dict) else {}
    return str(state[USER_KEY])  # always set by state_from_login; a KeyError means a missing login


async def state_from_login(request: Request, _run_input: RunAgentInput) -> dict[str, Any]:
    """Server-side state for every run: the logged-in user (the route's dependency already checked the login)."""
    return {USER_KEY: request.session[SESSION_USER_ID]}


root_agent = build_office_agent(default_model())
session_service = DatabaseSessionService(db_engine=engine)
agui_agent = ADKAgent.from_app(
    App(name=APP_NAME, root_agent=root_agent, resumability_config=ResumabilityConfig(is_resumable=True)),
    user_id_extractor=user_id_from_state,
    session_service=session_service,
    use_in_memory_services=False,
    use_thread_id_as_session_id=True,
    emit_interrupt_outcome=True,
)
