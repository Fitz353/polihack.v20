"""The office agent's run after every upload (product.md 3, step 4): read the document, then run the checks.

It acts for the case's notary, so it never has more rights than they do. Every tool call is one agent_action
row with its result or its error; a failed read stops the run, so checks never run on values that weren't read.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import SessionLocal
from app.models import AgentAction, AppUser, CaseFile, Document
from app.models.enums import Actor, Approval
from app.reading import DocumentReader, GeminiReader
from app.services import checks, reading

log = logging.getLogger(__name__)
OFFICE = Actor.OFFICE_AGENT


async def logged[T](
    db: AsyncSession,
    *,
    tool: str,
    args: dict[str, Any],
    user: AppUser,
    case_id: int | None,
    call: Callable[[], Awaitable[T]],
    summary: Callable[[T], dict[str, Any]],
    thread_id: str | None = None,
) -> T:
    """Runs one tool call and writes its agent_action row. An error is logged as it is, then raised again."""
    user_id = user.id  # read now: a rollback expires the loaded rows
    try:
        result = await call()
    except Exception as error:
        await db.rollback()  # nothing half-done stays
        db.add(_action(tool, args, user_id, case_id, thread_id=thread_id, error=f"{type(error).__name__}: {error}"))
        await db.commit()
        raise
    db.add(_action(tool, args, user_id, case_id, thread_id=thread_id, result=summary(result)))
    await db.commit()
    return result


def _action(tool: str, args: dict[str, Any], user_id: int, case_id: int | None, **outcome: Any) -> AgentAction:
    return AgentAction(
        actor=OFFICE,
        on_behalf_of_user_id=user_id,
        case_id=case_id,
        tool=tool,
        args=args,
        approval=Approval.NOT_NEEDED,
        **outcome,
    )


def default_reader() -> DocumentReader:
    key = settings.google_api_key
    return GeminiReader(key.get_secret_value() if key else None)


async def run_after_upload(
    db: AsyncSession, document_id: int, reader: DocumentReader, load_bytes: reading.LoadBytes
) -> None:
    document = await db.get(Document, document_id)
    case = await db.get(CaseFile, document.case_id) if document else None
    notary = await db.get(AppUser, case.notary_id) if case else None
    if document is None or case is None or notary is None:
        error = f"LookupError: document {document_id}, its case or its notary not found"
        db.add(
            AgentAction(
                actor=OFFICE,
                case_id=case.id if case else None,
                tool="after_upload",
                args={"document_id": document_id},
                approval=Approval.NOT_NEEDED,
                error=error,
            )
        )
        await db.commit()
        raise LookupError(error)
    document_id, case_id = document.id, case.id
    await logged(
        db,
        tool="read_document",
        args={"document_id": document_id},
        user=notary,
        case_id=case_id,
        call=lambda: reading.read_document(
            db, actor=OFFICE, user=notary, document_id=document_id, reader=reader, load_bytes=load_bytes
        ),
        summary=lambda fields: {"fields": [f.field_key for f in fields]},
    )
    await logged(
        db,
        tool="run_checks",
        args={"case_id": case_id},
        user=notary,
        case_id=case_id,
        call=lambda: checks.run_checks(db, actor=OFFICE, user=notary, case_id=case_id),
        summary=lambda results: {r.check_key: r.status for r in results},
    )


async def after_upload(document_id: int) -> None:
    """The background job the upload endpoint starts: `background_tasks.add_task(after_upload, document.id)`.
    Failures are in agent_action (the UI shows them); here they also go to the server log. Only a failure to
    write agent_action itself (the database is down) is in the server log alone."""
    async with SessionLocal() as db:
        try:
            await run_after_upload(db, document_id, default_reader(), reading.load_from_storage)
        except Exception:
            log.exception("Office agent run after upload of document %s failed", document_id)
