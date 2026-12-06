"""Case fields: the values the contract is built from, taken from what was read, confirmed only by the notary
(product.md 3, steps 6 and 9). A late document version marks what read the old version out of date."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.checks import fields as f
from app.checks.rules import normalize_cadastral, normalize_name, parse_area
from app.models import (
    AppUser,
    CaseField,
    CaseFile,
    CheckResult,
    Document,
    Draft,
    ExtractedField,
    case_field_source,
    check_result_document,
)
from app.models.enums import Actor, CaseStatus, CheckStatus, DocParty, DocType, DraftStatus, FieldStatus
from app.policy import AGENTS, Capability, check
from app.schemas.document import CaseField as CaseFieldOut
from app.schemas.document import Confirmed
from app.schemas.document import ExtractedField as ExtractedFieldOut
from app.services.checks import CaseNotFound, own_case

DT, P = DocType, DocParty
Source = tuple[DocType, DocParty, str]

# Each case field and the documents it is read from, most trusted first: its value is the first one found.
# Names come from the ID card; the property from the land registry extract (the office's own, the freshest).
CASE_FIELDS: dict[str, tuple[Source, ...]] = {
    "seller.full_name": (
        (DT.ID_CARD, P.SELLER, f.HOLDER_NAME),
        (DT.PROPERTY_TITLE, P.SELLER, f.OWNER_NAME),
        (DT.LAND_REGISTRY_EXTRACT, P.OFFICE, f.OWNER_NAME),
    ),
    "seller_spouse.full_name": ((DT.ID_CARD, P.SELLER_SPOUSE, f.HOLDER_NAME),),
    "buyer.full_name": ((DT.ID_CARD, P.BUYER, f.HOLDER_NAME),),
    "buyer_spouse.full_name": ((DT.ID_CARD, P.BUYER_SPOUSE, f.HOLDER_NAME),),
    "property.area_m2": ((DT.LAND_REGISTRY_EXTRACT, P.OFFICE, f.AREA_M2), (DT.PROPERTY_TITLE, P.SELLER, f.AREA_M2)),
    "property.area_type": (
        (DT.LAND_REGISTRY_EXTRACT, P.OFFICE, f.AREA_TYPE),
        (DT.PROPERTY_TITLE, P.SELLER, f.AREA_TYPE),
    ),
    "property.cadastral_number": (
        (DT.LAND_REGISTRY_EXTRACT, P.OFFICE, f.CADASTRAL_NUMBER),
        (DT.PROPERTY_TITLE, P.SELLER, f.CADASTRAL_NUMBER),
    ),
    "property.mortgage": ((DT.LAND_REGISTRY_EXTRACT, P.OFFICE, f.MORTGAGE),),
}


def _plain(value: str) -> str:
    return " ".join(value.casefold().split())


NORMALIZE: dict[str, Callable[[str], object]] = {
    "property.area_m2": parse_area,
    "property.cadastral_number": normalize_cadastral,
}


def normalized(field_key: str, value: str) -> object:
    """The value as the checks compare it (68,20 = 68.20 m²). Raises ValueError if it can't be read."""
    return NORMALIZE.get(field_key, normalize_name if field_key.endswith("full_name") else _plain)(value)


def is_clean(field_key: str, values: list[str]) -> bool:
    """Clean: read from two documents or more, all with the same value (product.md 3, step 6)."""
    try:
        return len(values) >= 2 and len({normalized(field_key, v) for v in values}) == 1
    except ValueError:
        return False


class ValueNotRead(ValueError):
    """The notary may confirm only a value one of the field's documents was read with."""


async def sync_fields(db: AsyncSession, case: CaseFile) -> None:
    """Builds the case fields from the current documents (called with the checks, in their transaction).
    A confirmed field keeps the value the notary confirmed (maybe picked from a conflict) while a current document
    still reads it; otherwise it goes out of date. Nothing is ever confirmed here."""
    rows = await db.execute(
        select(ExtractedField, Document.doc_type, Document.party)
        .join(Document, Document.id == ExtractedField.document_id)
        .where(Document.case_id == case.id, Document.is_current)
    )
    read: dict[Source, ExtractedField] = {(t, p, e.field_key): e for e, t, p in rows if e.value.strip()}
    stored = {c.field_key: c for c in await db.scalars(select(CaseField).where(CaseField.case_id == case.id))}
    for key, sources in CASE_FIELDS.items():
        found = [read[s] for s in sources if s in read]
        row = stored.get(key)
        if not found:  # nothing read (any more): no value is made up, and no old version stays its source
            if row is not None:
                await db.execute(delete(case_field_source).where(case_field_source.c.case_field_id == row.id))
            continue
        if row is None:
            row = CaseField(case_id=case.id, field_key=key, value=found[0].value, status=FieldStatus.UNCONFIRMED)
            db.add(row)
        elif row.status == FieldStatus.CONFIRMED and row.value in {e.value for e in found}:
            pass  # the notary's confirmed value is still read from a current document
        elif row.value != found[0].value:
            if row.status == FieldStatus.CONFIRMED:
                row.status = FieldStatus.OUT_OF_DATE
            row.value = found[0].value
        await db.flush()
        await db.execute(delete(case_field_source).where(case_field_source.c.case_field_id == row.id))
        await db.execute(
            insert(case_field_source), [{"case_field_id": row.id, "extracted_field_id": e.id} for e in found]
        )


async def mark_out_of_date(db: AsyncSession, case_id: int, old_document_id: int) -> None:
    """A newer version replaced this document: what read it goes out of date (product.md 3, step 9). The caller
    commits; the office agent's run then reads the new version and runs the checks again."""
    read_it = select(check_result_document.c.check_result_id).where(
        check_result_document.c.document_id == old_document_id
    )
    await db.execute(update(CheckResult).where(CheckResult.id.in_(read_it)).values(status=CheckStatus.OUT_OF_DATE))
    from_it = (
        select(case_field_source.c.case_field_id)
        .join(ExtractedField, ExtractedField.id == case_field_source.c.extracted_field_id)
        .where(ExtractedField.document_id == old_document_id)
    )
    await db.execute(
        update(CaseField)
        .where(CaseField.id.in_(from_it), CaseField.status == FieldStatus.CONFIRMED)
        .values(status=FieldStatus.OUT_OF_DATE)
    )
    await db.execute(
        update(Draft)
        .where(Draft.case_id == case_id, Draft.status.in_([DraftStatus.GENERATED, DraftStatus.APPROVED]))
        .values(status=DraftStatus.OUT_OF_DATE)
    )
    # An approved case reopens: its approval was of data that just changed.
    await db.execute(
        update(CaseFile)
        .where(CaseFile.id == case_id, CaseFile.status == CaseStatus.APPROVED)
        .values(status=CaseStatus.OPEN)
    )


async def _out(db: AsyncSession, rows: list[CaseField]) -> list[CaseFieldOut]:
    links = await db.execute(
        select(case_field_source.c.case_field_id, ExtractedField)
        .join(ExtractedField, ExtractedField.id == case_field_source.c.extracted_field_id)
        .where(case_field_source.c.case_field_id.in_([r.id for r in rows]))
        .order_by(ExtractedField.id)
    )
    sources: dict[int, list[ExtractedField]] = {}
    for field_id, extracted in links:
        sources.setdefault(field_id, []).append(extracted)
    return [
        CaseFieldOut(
            id=r.id,
            field_key=r.field_key,
            value=r.value,
            status=r.status,
            clean=is_clean(r.field_key, [e.value for e in sources.get(r.id, [])]),
            sources=[ExtractedFieldOut.model_validate(e) for e in sources.get(r.id, [])],
            confirmed_by_id=r.confirmed_by_id,
            confirmed_at=r.confirmed_at,
        )
        for r in rows
    ]


async def _rows(db: AsyncSession, case_id: int) -> list[CaseField]:
    query = select(CaseField).where(CaseField.case_id == case_id).order_by(CaseField.id)
    return list(await db.scalars(query.execution_options(populate_existing=True)))


async def list_fields(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> list[CaseFieldOut]:
    check(actor, Capability.READ_DOCUMENTS, on_behalf_of=user.role if actor in AGENTS else None)
    await own_case(db, user, case_id)
    return await _out(db, await _rows(db, case_id))


def _confirm(row: CaseField, user: AppUser) -> None:
    row.status, row.confirmed_by_id, row.confirmed_at = FieldStatus.CONFIRMED, user.id, datetime.now(UTC)


async def confirm_field(
    db: AsyncSession, *, actor: Actor, user: AppUser, field_id: int, value: str | None = None
) -> CaseFieldOut:
    """Notary only, never an agent (the policy says USER_ONLY). With a value, the notary picks one of the values
    the field's documents were read with (a conflict: 68.20 vs 62.40); any other value is refused."""
    check(actor, Capability.CONFIRM_FIELDS)
    row = await db.get(CaseField, field_id, with_for_update=True)
    if row is None:
        raise CaseNotFound(field_id)
    await own_case(db, user, row.case_id)
    if value is not None:
        read = await db.scalars(
            select(ExtractedField.value)
            .join(case_field_source, case_field_source.c.extracted_field_id == ExtractedField.id)
            .join(Document, Document.id == ExtractedField.document_id)
            .where(case_field_source.c.case_field_id == row.id, Document.is_current)
        )
        if value not in set(read):  # only a current version's value: never one a newer upload replaced
            raise ValueNotRead(f"{value!r} was not read from any of this field's current documents")
        row.value = value
    _confirm(row, user)
    await db.commit()
    [out] = await _out(db, [row])
    return out


async def confirm_clean(db: AsyncSession, *, actor: Actor, user: AppUser, case_id: int) -> Confirmed:
    """Notary only: every clean field that isn't confirmed yet, in one click."""
    check(actor, Capability.CONFIRM_FIELDS)
    await own_case(db, user, case_id, lock=True)
    rows = await _rows(db, case_id)
    clean = [out.id for out in await _out(db, rows) if out.clean and out.status != FieldStatus.CONFIRMED]
    for row in rows:
        if row.id in clean:
            _confirm(row, user)
    await db.commit()
    return Confirmed(confirmed=len(clean))
