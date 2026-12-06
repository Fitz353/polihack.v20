"""NOTARLY's tools over MCP, at /api/mcp/ (TEAM_PLAN 3.3: MCP Apps). Outside agents (Claude Desktop, an MCP
inspector) and our own chat call the same services as the REST API, as Actor.MCP_AGENT, so the policy applies:
reads and checks are allowed, writes are not offered here. Each call is one agent_action row.

Who is calling: the logged-in user's session cookie (our chat), or `Authorization: Bearer <MCP_TOKEN>` for an outside
agent, which then acts for the office's notary. Never an argument.

`compare_documents` is an MCP App: it names its own UI (`ui://notarly/compare.html`), which the host renders in a
sandboxed iframe and fills with the tool's result: the case's disagreeing fields side by side, with quotes.
"""

import secrets
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from fastmcp.apps import AppConfig
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import views
from app.agent.office_run import logged
from app.api.deps import SESSION_USER_ID
from app.config import settings
from app.db import SessionLocal
from app.models import AppUser, CaseFile
from app.models.enums import Actor, FieldStatus, Role
from app.services import auth, cases, checks, fields

MCP = Actor.MCP_AGENT
COMPARE_UI = "ui://notarly/compare.html"
COMPARE_HTML = (Path(__file__).parent / "compare.html").read_text(encoding="utf-8")  # read once, at import
mcp = FastMCP("NOTARLY", instructions="A Romanian notary's office: its cases, their checks and document conflicts.")

# Tests point this at their rolled-back session.
open_session: Callable[[], Any] = SessionLocal


async def _caller(db: AsyncSession) -> AppUser:
    request = get_http_request()
    token = settings.mcp_token
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if token is not None and given and secrets.compare_digest(given, token.get_secret_value()):
        notary = await db.scalar(select(AppUser).where(AppUser.role == Role.NOTARY).order_by(AppUser.id))
        if notary is not None:
            return notary
    user_id = request.session.get(SESSION_USER_ID) if "session" in request.scope else None
    user = await auth.get_user(db, user_id) if user_id is not None else None
    if user is None:
        raise ToolError("Not logged in: sign in to NOTARLY, or send the office's MCP token")
    return user


async def _run[T](
    tool: str,
    args: dict[str, Any],
    case_id: int | None,
    call: Callable[[AsyncSession, AppUser], Awaitable[T]],
    summary: Callable[[T], dict[str, Any]],
) -> T:
    async with open_session() as db:
        user = await _caller(db)
        if case_id is not None and await db.get(CaseFile, case_id) is None:
            raise ToolError(f"No case {case_id}")
        try:
            return await logged(
                db,
                tool=tool,
                args=args,
                user=user,
                case_id=case_id,
                call=lambda: call(db, user),
                summary=summary,
                actor=MCP,
            )
        except ToolError:
            raise
        except Exception as error:  # the real reason, never a success (CLAUDE.md rule 6)
            raise ToolError(f"{type(error).__name__}: {error}") from error


def _label(key: str) -> str:
    return key.replace(".", " ").replace("_", " ").capitalize()


@mcp.tool
async def list_cases() -> list[dict[str, Any]]:
    """The caller's cases, soonest appointment first, each with what blocks it (or Ready)."""
    found = await _run(
        "list_cases", {}, None, lambda db, user: cases.list_cases(db, user=user), lambda c: {"cases": len(c)}
    )
    return [c.model_dump(mode="json", include={"id", "number", "status", "appointment_at", "reason"}) for c in found]


@mcp.tool
async def run_checks(case_id: int) -> dict[str, Any]:
    """Runs the 7 checks on a case's current documents and returns each result."""
    results = await _run(
        "run_checks",
        {"case_id": case_id},
        case_id,
        lambda db, user: checks.run_checks(db, actor=MCP, user=user, case_id=case_id),
        lambda r: {"checks": len(r)},
    )
    return {r.check_key: {"status": r.status, "details": r.details} for r in results}


async def _conflicts(db: AsyncSession, user: AppUser, case_id: int) -> dict[str, Any]:
    form = await fields.list_fields(db, actor=MCP, user=user, case_id=case_id)
    documents = {d.id: d for d in await cases.list_documents(db, actor=MCP, user=user, case_id=case_id)}
    number = (await db.get(CaseFile, case_id)).number  # type: ignore[union-attr]  # checked in _run
    found = []
    for field in form:
        pair = views.differing(field)
        if pair is None:
            continue
        sides = []
        for read in pair:
            document = documents.get(read.document_id)
            sides.append(
                {
                    "document": _label(document.doc_type.value) if document else f"Document {read.document_id}",
                    "page": read.page,
                    "quote": read.quote,
                    "value": read.value,
                }
            )
        found.append(
            {
                "field": _label(field.field_key),
                "confirmed": field.status == FieldStatus.CONFIRMED,
                "value": field.value,
                "left": sides[0],
                "right": sides[1],
            }
        )
    return {"case_id": case_id, "case_number": number, "conflicts": found}


@mcp.tool(app=AppConfig(resource_uri=COMPARE_UI))
async def compare_documents(case_id: int) -> dict[str, Any]:
    """Each field of a case whose documents disagree (e.g. the apartment's area), the two readings side by side with
    their page and word-for-word quote, and whether the notary already confirmed a value. Shown as an app."""
    return await _run(
        "compare_documents",
        {"case_id": case_id},
        case_id,
        lambda db, user: _conflicts(db, user, case_id),
        lambda found: {"conflicts": [c["field"] for c in found["conflicts"]]},
    )


@mcp.resource(COMPARE_UI)
def compare_view() -> str:
    """The comparison app: plain HTML and JS, no outside scripts (the default CSP allows none)."""
    return COMPARE_HTML


# The MCP endpoint, mounted by main.py. Stateless JSON: each POST is one JSON-RPC call, so a browser host needs
# no session or event stream. The Vite dev server's host and origin are allowed next to the backend's own.
http_app = mcp.http_app(
    path="/",
    json_response=True,
    stateless_http=True,
    allowed_hosts=["localhost:5173", "127.0.0.1:5173"],
    allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
)
