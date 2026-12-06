"""Run the 7 checks on a case and store the results (product.md 3-4). REST, the office agent's tools and MCP all
call these functions; they enforce the policy. Logging an agent's call to agent_action is the tool layer's job."""

from datetime import UTC

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.checks import CaseSnapshot, DocView, RequirementView, run_all
from app.models import AppUser, CaseFile, CheckResult, Document, DocumentRequirement, check_result_document
from app.models.enums import Actor, Role
from app.policy import AGENTS, Capability, check
from app.schemas.document import CheckResult as CheckResultOut


class CaseNotFound(LookupError):
    """No such case, or not one of the caller's: the same answer, so case ids can't be probed."""


def _allow(actor: Actor, user: AppUser) -> None:
    check(actor, Capability.RUN_CHECKS, on_behalf_of=user.role if actor in AGENTS else None)


async def own_case(db: AsyncSession, user: AppUser, case_id: int, *, lock: bool = False) -> CaseFile:
    case = await db.get(CaseFile, case_id, with_for_update=lock)
    if case is None or user.role != Role.NOTARY or case.notary_id != user.id:
        raise CaseNotFound(case_id)
    return case


async def snapshot(db: AsyncSession, case: CaseFile) -> CaseSnapshot:
    requirements = await db.scalars(
        select(DocumentRequirement).where(DocumentRequirement.contract_type == case.contract_type)
    )
    documents = await db.scalars(
        select(Document).where(Document.case_id == case.id, Document.is_current).options(selectinload(Document.fields))
    )
    return CaseSnapshot(
        property_type=case.property_type,
        facts=case.facts,
        # Appointments are in office hours (9-17 Romanian time), so the UTC date is the local date.
        appointment_on=case.appointment_at.astimezone(UTC).date() if case.appointment_at else None,
        requirements=tuple(
            RequirementView(r.doc_type, r.from_party, r.condition, r.validity_kind, r.validity_amount, r.phase)
            for r in requirements
        ),
        documents=tuple(
            DocView(d.id, d.doc_type, d.party, {f.field_key: f.value for f in d.fields}) for d in documents
        ),
    )


async def _results(db: AsyncSession, case_id: int) -> list[CheckResultOut]:
    rows = await db.scalars(
        select(CheckResult)
        .where(CheckResult.case_id == case_id)
        .order_by(CheckResult.id)
        .execution_options(populate_existing=True)
    )
    results = list(rows)
    links = await db.execute(
        select(check_result_document.c.check_result_id, check_result_document.c.document_id).where(
            check_result_document.c.check_result_id.in_([r.id for r in results])
        )
    )
    read: dict[int, list[int]] = {}
    for result_id, document_id in links:
        read.setdefault(result_id, []).append(document_id)
    return [
        CheckResultOut(
            check_key=r.check_key,
            status=r.status,
            details=r.details,
            document_ids=sorted(read.get(r.id, [])),
            updated_at=r.updated_at,
        )
        for r in results
    ]


async def list_checks(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[CheckResultOut]:
    _allow(actor, user)
    await own_case(db, user, case_id)
    return await _results(db, case_id)


async def run_checks(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[CheckResultOut]:
    """Runs every check on the case's current documents and replaces the stored results. Each result links to the
    document versions it read, so a later version finds exactly the results it makes out of date."""
    _allow(actor, user)
    # Locked until the commit: the notary and the office agent may run the checks at the same moment.
    case = await own_case(db, user, case_id, lock=True)
    findings = run_all(await snapshot(db, case))
    stored = {r.check_key: r for r in await db.scalars(select(CheckResult).where(CheckResult.case_id == case.id))}
    for finding in findings:
        row = stored.get(finding.check_key)
        if row is None:
            row = CheckResult(case_id=case.id, check_key=finding.check_key)
            db.add(row)
            stored[finding.check_key] = row
        row.status, row.details = finding.status, finding.details
        row.updated_at = func.now()  # "last checked", even when nothing changed
    await db.flush()
    ids = [stored[f.check_key].id for f in findings]
    await db.execute(delete(check_result_document).where(check_result_document.c.check_result_id.in_(ids)))
    links = [
        {"check_result_id": stored[f.check_key].id, "document_id": doc_id}
        for f in findings
        for doc_id in f.document_ids
    ]
    if links:
        await db.execute(insert(check_result_document), links)
    from app.services.fields import sync_fields  # these import this module
    from app.services.legal import open_questions

    await sync_fields(db, case)
    await open_questions(db, case, findings)
    await db.commit()
    return await _results(db, case.id)
