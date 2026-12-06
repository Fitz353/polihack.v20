"""Reading uploaded documents into extracted_field rows (product.md 3, step 4), and the audit trail."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AgentAction, AppUser, CaseFile, Document, ExtractedField
from app.models.enums import Actor, Role
from app.policy import AGENTS, Capability, PermissionDenied, check
from app.reading import DocumentReader, ReadingError
from app.schemas.document import AgentAction as AgentActionOut
from app.schemas.document import ExtractedField as ExtractedFieldOut
from app.services.checks import CaseNotFound, own_case

LoadBytes = Callable[[Document], Awaitable[bytes]]

# Where uploads live: `storage_path` is relative to it. The upload endpoint (Seceac) writes there; if it moves
# to a setting, change it here too.
UPLOAD_ROOT = Path(__file__).resolve().parents[3] / "uploads"


def _read_inside(root: Path, document: Document) -> bytes:
    base = root.resolve()
    path = (base / document.storage_path).resolve()
    if not path.is_relative_to(base):
        raise ReadingError(f"Document {document.id}: its file is outside the upload folder")
    try:
        return path.read_bytes()
    except OSError as error:
        raise ReadingError(f"Can't open the uploaded file of document {document.id}") from error


async def load_from_storage(document: Document, root: Path = UPLOAD_ROOT) -> bytes:
    """The uploaded file's bytes, read off the event loop. Only files inside the upload folder; errors name the
    document, never a server path."""
    return await asyncio.to_thread(_read_inside, root, document)


async def _own_document(db: AsyncSession, actor: Actor, user: AppUser, document_id: int) -> Document:
    check(actor, Capability.READ_DOCUMENTS, on_behalf_of=user.role if actor in AGENTS else None)
    document = await db.get(Document, document_id)
    if document is None:
        raise CaseNotFound(document_id)
    await own_case(db, user, document.case_id)
    return document


async def _fields(db: AsyncSession, document_id: int) -> list[ExtractedFieldOut]:
    rows = await db.scalars(
        select(ExtractedField).where(ExtractedField.document_id == document_id).order_by(ExtractedField.id)
    )
    return [ExtractedFieldOut.model_validate(row) for row in rows]


async def document_fields(
    db: AsyncSession, *, actor: Actor, user: AppUser, document_id: int
) -> list[ExtractedFieldOut]:
    await _own_document(db, actor, user, document_id)
    return await _fields(db, document_id)


async def read_document(
    db: AsyncSession,
    *,
    actor: Actor,
    user: AppUser,
    document_id: int,
    reader: DocumentReader,
    load_bytes: LoadBytes = load_from_storage,
) -> list[ExtractedFieldOut]:
    """Reads one document version and replaces its fields. On any error nothing is stored: no fields that
    weren't read (CLAUDE.md rule 6)."""
    document = await _own_document(db, actor, user, document_id)
    values = await reader.read(document.doc_type, await load_bytes(document), document.mime_type)
    await db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
    db.add_all(
        ExtractedField(document_id=document.id, field_key=v.key, value=v.value, page=v.page, quote=v.quote)
        for v in values
    )
    await db.commit()
    return await _fields(db, document.id)


async def list_agent_actions(db: AsyncSession, *, user: AppUser, case_id: int | None) -> list[AgentActionOut]:
    """The audit trail of the notary's own cases, newest first."""
    if user.role != Role.NOTARY:
        raise PermissionDenied(Actor(user.role), Capability.READ_DOCUMENTS, "only the notary sees the agents' actions")
    query = (
        select(AgentAction)
        .join(CaseFile, CaseFile.id == AgentAction.case_id)
        .where(CaseFile.notary_id == user.id)
        .order_by(AgentAction.id.desc())
    )
    if case_id is not None:
        await own_case(db, user, case_id)
        query = query.where(AgentAction.case_id == case_id)
    return [AgentActionOut.model_validate(row) for row in await db.scalars(query)]
