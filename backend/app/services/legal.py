"""Legal questions (product.md 3, step 5): the checks flag them, only the notary decides. Code opens a question
when a check needs the notary's judgement (a married party: spouse consent; a mortgage on the extract); it never
answers one."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks.inputs import Finding
from app.models import AppUser, CaseFile, LegalQuestion
from app.models.enums import Actor, CheckKey, CheckStatus, LegalQuestionKind, LegalQuestionStatus
from app.policy import AGENTS, Capability, check
from app.schemas.document import LegalQuestion as LegalQuestionOut
from app.services.checks import CaseNotFound, own_case


class DecisionRejected(ValueError):
    """The decision can't be stored: empty, or the question was already decided."""


def _questions(findings: list[Finding]) -> dict[LegalQuestionKind, str]:
    asked: dict[LegalQuestionKind, str] = {}
    for f in findings:
        if f.status != CheckStatus.NEEDS_REVIEW:
            continue
        if f.check_key == CheckKey.MARRIAGE and f.details.get("married"):
            parties = ", ".join(f.details["married"])
            asked[LegalQuestionKind.SPOUSE_CONSENT] = f"Married: {parties}. Is the spouse's consent needed?"
        elif f.check_key == CheckKey.MORTGAGE:
            on_extract = f.details.get("on_extract") or "declared by the seller"
            asked[LegalQuestionKind.MORTGAGE] = f"Mortgage ({on_extract}): how is it handled at the sale?"
    return asked


async def open_questions(db: AsyncSession, case: CaseFile, findings: list[Finding]) -> None:
    """Called with the checks, in their transaction: one question per kind, opened once (a decided one stays)."""
    existing = set(await db.scalars(select(LegalQuestion.kind).where(LegalQuestion.case_id == case.id)))
    for kind, question in _questions(findings).items():
        if kind not in existing:
            db.add(LegalQuestion(case_id=case.id, kind=kind, question=question))


async def list_questions(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[LegalQuestionOut]:
    check(actor, Capability.READ_DOCUMENTS, on_behalf_of=user.role if actor in AGENTS else None)
    await own_case(db, user, case_id)
    rows = await db.scalars(
        select(LegalQuestion)
        .where(LegalQuestion.case_id == case_id)
        .order_by(LegalQuestion.id)
        .execution_options(populate_existing=True)
    )
    return [LegalQuestionOut.model_validate(r) for r in rows]


async def decide(db: AsyncSession, *, actor: Actor, user: AppUser, question_id: int, decision: str) -> LegalQuestionOut:
    """Notary only (USER_ONLY): never an agent."""
    check(actor, Capability.DECIDE_LEGAL_QUESTION)
    row = await db.get(LegalQuestion, question_id, with_for_update=True)
    if row is None:
        raise CaseNotFound(question_id)
    await own_case(db, user, row.case_id)
    if row.decision is not None:
        raise DecisionRejected("This question is already decided")
    if not decision.strip():
        raise DecisionRejected("Write the decision")
    row.decision, row.decided_by_id, row.decided_at = decision.strip(), user.id, datetime.now(UTC)
    row.status = LegalQuestionStatus.DECIDED
    await db.commit()
    return LegalQuestionOut.model_validate(row)
