"""The contract draft (product.md 3, steps 7-8): filled from confirmed data only, approved or sent back by the
notary. A missing value blocks the generation with the list of what is missing; nothing is ever guessed."""

import asyncio
import io
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from docxtpl import DocxTemplate
from jinja2 import Environment, StrictUndefined, UndefinedError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks.requirements import answer
from app.checks.rules import NO_MORTGAGE
from app.models import AppUser, CaseField, CaseFile, Draft, LegalQuestion
from app.models.enums import Actor, CaseStatus, DraftStatus, FieldStatus, LegalQuestionStatus
from app.policy import AGENTS, Capability, check
from app.reading import ReadingError
from app.schemas.document import Draft as DraftOut
from app.schemas.document import DraftBlocked
from app.services import reading
from app.services.checks import CaseNotFound, own_case

# PLACEHOLDER: replace with the office's template from Mara and Ionela (roadmap, Phase 2 notes). Its {{ names }}
# are the case field keys with "_" for ".", plus case_number, today and the section flags below.
TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "apartment_sale.docx"
ALWAYS = (
    "seller.full_name",
    "buyer.full_name",
    "property.area_m2",
    "property.area_type",
    "property.cadastral_number",
    "property.mortgage",
)


class NotReady(Exception):
    """The draft can't be generated yet; `blocked` says what is missing, for the notary and the agent."""

    def __init__(self, blocked: DraftBlocked) -> None:
        super().__init__(blocked.model_dump_json())
        self.blocked = blocked


class DraftStateError(ValueError):
    """The draft isn't in a state that allows this (e.g. approving one that is out of date)."""


def _allow(actor: Actor, user: AppUser, capability: Capability) -> None:
    check(actor, capability, on_behalf_of=user.role if actor in AGENTS else None)


def _render(template: Path, context: dict[str, Any]) -> bytes:
    doc = DocxTemplate(template)
    doc.render(context, jinja_env=Environment(undefined=StrictUndefined, autoescape=False))
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _read_inside(root: Path, relative: str) -> bytes:
    base = root.resolve()
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise OSError("outside the upload folder")
    return path.read_bytes()


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


async def _context(db: AsyncSession, case: CaseFile) -> dict[str, Any]:
    """The template's values, or NotReady with every unconfirmed field and open legal question."""
    seller_married = answer(case.facts, "seller", "married") is True
    buyer_married = answer(case.facts, "buyer", "married") is True
    needed = [
        *ALWAYS,
        *(["seller_spouse.full_name"] if seller_married else []),
        *(["buyer_spouse.full_name"] if buyer_married else []),
    ]
    rows = {r.field_key: r for r in await db.scalars(select(CaseField).where(CaseField.case_id == case.id))}
    unconfirmed = [k for k in needed if k not in rows or rows[k].status != FieldStatus.CONFIRMED]
    questions = list(
        await db.scalars(
            select(LegalQuestion.id).where(
                LegalQuestion.case_id == case.id, LegalQuestion.status == LegalQuestionStatus.OPEN
            )
        )
    )
    if unconfirmed or questions:
        raise NotReady(
            DraftBlocked(unconfirmed_fields=unconfirmed, missing_placeholders=[], open_legal_questions=questions)
        )
    mortgage = rows["property.mortgage"].value
    return {
        **{k.replace(".", "_"): rows[k].value for k in needed},
        "case_number": case.number,
        "today": datetime.now(UTC).date().strftime("%d.%m.%Y"),
        "seller_married": seller_married,
        "buyer_married": buyer_married,
        "mortgage": mortgage.strip().casefold() not in NO_MORTGAGE,
    }


async def generate(
    db: AsyncSession,
    *,
    actor: Actor,
    user: AppUser,
    case_id: int,
    root: Path = reading.UPLOAD_ROOT,
    template: Path = TEMPLATE,
) -> DraftOut:
    """A new draft version from confirmed data. Raises NotReady with what is missing."""
    _allow(actor, user, Capability.GENERATE_DRAFT)
    case = await own_case(db, user, case_id, lock=True)
    context = await _context(db, case)
    try:
        data = await asyncio.to_thread(_render, template, context)
    except UndefinedError as error:  # the template names a value we don't have
        raise NotReady(
            DraftBlocked(unconfirmed_fields=[], missing_placeholders=[str(error)], open_legal_questions=[])
        ) from error
    version = (await db.scalar(select(func.max(Draft.version)).where(Draft.case_id == case.id)) or 0) + 1
    relative = f"case-{case.id}/drafts/v{version}-{uuid.uuid4().hex}.docx"
    await asyncio.to_thread(_write, root / relative, data)
    draft = Draft(case_id=case.id, version=version, status=DraftStatus.GENERATED, storage_path=relative)
    db.add(draft)
    await db.commit()
    return DraftOut.model_validate(draft)


async def _latest(db: AsyncSession, case_id: int) -> Draft | None:
    query = select(Draft).where(Draft.case_id == case_id).order_by(Draft.version.desc()).limit(1)
    return await db.scalar(query.execution_options(populate_existing=True))


async def current(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> DraftOut:
    _allow(actor, user, Capability.READ_DOCUMENTS)
    await own_case(db, user, case_id)
    draft = await _latest(db, case_id)
    if draft is None:
        raise CaseNotFound(case_id)
    return DraftOut.model_validate(draft)


async def _decidable(db: AsyncSession, user: AppUser, draft_id: int) -> tuple[Draft, CaseFile]:
    draft = await db.get(Draft, draft_id, with_for_update=True)
    if draft is None:
        raise CaseNotFound(draft_id)
    case = await own_case(db, user, draft.case_id, lock=True)
    latest = await _latest(db, case.id)
    if draft.status != DraftStatus.GENERATED or latest is None or latest.id != draft.id:
        raise DraftStateError(
            f"Draft v{draft.version} is {draft.status}; only the newest generated draft can be decided"
        )
    return draft, case


async def approve(db: AsyncSession, *, actor: Actor, user: AppUser, draft_id: int) -> DraftOut:
    """Notary only (USER_ONLY): approves the newest draft, which locks the case until a late document arrives."""
    check(actor, Capability.APPROVE_DRAFT)
    draft, case = await _decidable(db, user, draft_id)
    draft.status, draft.approved_by_id, draft.approved_at = DraftStatus.APPROVED, user.id, datetime.now(UTC)
    case.status = CaseStatus.APPROVED
    await db.commit()
    return DraftOut.model_validate(draft)


async def send_back(db: AsyncSession, *, actor: Actor, user: AppUser, draft_id: int, comment: str) -> DraftOut:
    check(actor, Capability.APPROVE_DRAFT)
    if not comment.strip():
        raise DraftStateError("Say what to change")
    draft, _ = await _decidable(db, user, draft_id)
    draft.status, draft.comment = DraftStatus.SENT_BACK, comment.strip()
    await db.commit()
    return DraftOut.model_validate(draft)


async def file_of(
    db: AsyncSession, *, actor: Actor, user: AppUser, draft_id: int, root: Path = reading.UPLOAD_ROOT
) -> tuple[Draft, bytes]:
    _allow(actor, user, Capability.READ_DOCUMENTS)
    draft = await db.get(Draft, draft_id)
    if draft is None:
        raise CaseNotFound(draft_id)
    case = await own_case(db, user, draft.case_id)
    try:
        return draft, await asyncio.to_thread(_read_inside, root, draft.storage_path)
    except OSError as error:
        raise ReadingError(f"Can't open the file of draft {draft_id} of case {case.number}") from error
