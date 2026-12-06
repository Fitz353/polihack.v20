"""Uploading documents and serving their files (product.md 3, step 3). A new upload of the same document is a new
version: the old row stays, with is_current cleared, so checks that read it can be marked out of date."""

import asyncio
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppUser, Document
from app.models.enums import Actor, DocParty, DocType
from app.policy import AGENTS, Capability, PermissionDenied, check
from app.services import fields, reading
from app.services.cases import OWN_DOCS, visible_case
from app.services.checks import CaseNotFound

# What the office agent can read (Gemini takes PDFs and images).
ALLOWED_TYPES = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}
MAX_BYTES = 10 * 1024 * 1024


class UploadRejected(ValueError):
    """The file can't be stored: wrong type, empty or too big. The message says which, for the user."""


def _write(root: Path, relative: str, data: bytes) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _remove(root: Path, relative: str) -> None:
    (root / relative).unlink(missing_ok=True)


async def upload(
    db: AsyncSession,
    *,
    actor: Actor,
    user: AppUser,
    case_id: int,
    doc_type: DocType,
    party: DocParty,
    filename: str,
    mime_type: str,
    data: bytes,
    root: Path = reading.UPLOAD_ROOT,
) -> Document:
    """Stores the file and a new current version. A seller or buyer uploads only their side's documents; the
    office's own documents (land registry extract) only the notary."""
    check(actor, Capability.UPLOAD_DOCUMENT, on_behalf_of=user.role if actor in AGENTS else None)
    case, role = await visible_case(db, user, case_id)
    if role is not None and party not in OWN_DOCS[role]:
        raise PermissionDenied(actor, Capability.UPLOAD_DOCUMENT, f"a {role} uploads only their side's documents")
    extension = ALLOWED_TYPES.get(mime_type)
    if extension is None:
        raise UploadRejected("Only PDF, JPEG or PNG files can be uploaded")
    if not data:
        raise UploadRejected("The file is empty")
    if len(data) > MAX_BYTES:
        raise UploadRejected(f"The file is larger than {MAX_BYTES // (1024 * 1024)} MB")

    await db.refresh(case, with_for_update=True)  # one upload at a time per case: versions don't collide
    current = await db.scalar(
        select(Document).where(
            Document.case_id == case.id, Document.doc_type == doc_type, Document.party == party, Document.is_current
        )
    )
    if current is not None:
        current.is_current = False
        await db.flush()  # before the insert: only one current version may exist
        await fields.mark_out_of_date(db, case.id, current.id)

    relative = f"case-{case.id}/{uuid.uuid4().hex}{extension}"
    await asyncio.to_thread(_write, root, relative, data)
    document = Document(
        case_id=case.id,
        doc_type=doc_type,
        party=party,
        version=current.version + 1 if current else 1,
        is_current=True,
        uploaded_by_id=user.id,
        filename=Path(filename).name[:255] or f"{doc_type}{extension}",
        storage_path=relative,
        mime_type=mime_type,
        size_bytes=len(data),
    )
    db.add(document)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        await asyncio.to_thread(_remove, root, relative)  # no file without its row
        raise
    return document


async def file_of(
    db: AsyncSession, *, actor: Actor, user: AppUser, document_id: int, root: Path = reading.UPLOAD_ROOT
) -> tuple[Document, bytes]:
    """The document and its file's bytes, for the notary or the side that brings it."""
    check(actor, Capability.READ_DOCUMENTS, on_behalf_of=user.role if actor in AGENTS else None)
    document = await db.get(Document, document_id)
    if document is None:
        raise CaseNotFound(document_id)
    _, role = await visible_case(db, user, document.case_id)
    if role is not None and document.party not in OWN_DOCS[role]:
        raise CaseNotFound(document_id)
    return document, await reading.load_from_storage(document, root)
