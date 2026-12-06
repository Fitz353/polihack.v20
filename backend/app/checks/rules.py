"""The 7 checks (docs/product.md 4). Each takes the case snapshot and returns one Finding.

Status order when a check has several problems: CONFLICT (the data disagrees or a document expired) wins over
MISSING (a document or value isn't there yet), which wins over NEEDS_REVIEW (a value the code can't judge).
"""

import re
import unicodedata
from calendar import monthrange
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from app.checks import fields
from app.checks.inputs import CaseSnapshot, DocView, Finding
from app.checks.requirements import answer, applies
from app.models.enums import CheckKey, CheckStatus, DocParty, DocType, Phase, ValidityKind

DT, P = DocType, DocParty
SELLER_ID = (DT.ID_CARD, P.SELLER)
TITLE = (DT.PROPERTY_TITLE, P.SELLER)
EXTRACT = (DT.LAND_REGISTRY_EXTRACT, P.OFFICE)


def _ref(doc_type: DocType, party: DocParty) -> str:
    return f"{party}.{doc_type}"


def _status(conflict: bool, missing: bool, review: bool) -> CheckStatus:
    if conflict:
        return CheckStatus.CONFLICT
    if missing:
        return CheckStatus.MISSING
    if review:
        return CheckStatus.NEEDS_REVIEW
    return CheckStatus.PASSED


def check_completeness(snapshot: CaseSnapshot) -> Finding:
    """Every applicable must-have document has a current version. A row that depends on an unanswered question
    (married? divorced?) keeps the check open: it can't pass until the question is answered."""
    missing, unanswered, found = [], [], []
    for req in snapshot.requirements:
        doc = snapshot.document(req.doc_type, req.from_party)
        applicable = applies(req, snapshot.facts, snapshot.property_type)
        if req.phase != Phase.MUST_HAVE or applicable is False:
            continue
        if doc is not None:
            found.append(doc.id)
        elif applicable is None:
            unanswered.append({"doc_type": req.doc_type, "party": req.from_party, "condition": req.condition})
        else:
            missing.append({"doc_type": req.doc_type, "party": req.from_party})
    status = CheckStatus.MISSING if missing or unanswered else CheckStatus.PASSED
    return Finding(CheckKey.COMPLETENESS, status, {"missing": missing, "unanswered": unanswered}, tuple(found))


def normalize_name(value: str) -> str:
    """Case, spaces and diacritics don't matter: "Popa  Andrei-Ştefan" = "popa andrei-stefan"."""
    stripped = "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))
    return " ".join(stripped.casefold().split())


def normalize_cadastral(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def parse_area(value: str) -> Decimal:
    """'74,50 m²' → Decimal('74.50'). Exact decimal, never a float."""
    number = re.sub(r"(m²|mp|m2|sqm)$", "", value.strip(), flags=re.IGNORECASE).strip().replace(",", ".")
    try:
        return Decimal(number)
    except InvalidOperation as error:
        raise ValueError(f"not an area: {value!r}") from error


def _compare(
    snapshot: CaseSnapshot,
    key: CheckKey,
    field_key: str,
    sources: list[tuple[DocType, DocParty, str]],
    normalize: Callable[[str], object],
) -> Finding:
    """The same value on every source document. `sources` holds (doc type, party, field key on that document)."""
    values: dict[str, str] = {}
    missing: list[str] = []
    unreadable: list[str] = []
    normalized: set[object] = set()
    read: list[int] = []
    for doc_type, party, source_field in sources:
        ref = _ref(doc_type, party)
        doc = snapshot.document(doc_type, party)
        if doc is None:
            missing.append(ref)
            continue
        read.append(doc.id)
        raw = doc.fields.get(source_field)
        if raw is None or not raw.strip():  # a blank value was not read
            missing.append(f"{ref}:{source_field}")
            continue
        values[ref] = raw
        try:
            normalized.add(normalize(raw))
        except ValueError:
            unreadable.append(ref)
    status = _status(len(normalized) > 1, bool(missing), bool(unreadable))
    details = {"field": field_key, "values": values, "missing": missing, "unreadable": unreadable}
    return Finding(key, status, details, tuple(read))


def check_owner(snapshot: CaseSnapshot) -> Finding:
    """The seller's ID = the owner on the property title = the owner on the land registry extract."""
    sources = [(*SELLER_ID, fields.HOLDER_NAME), (*TITLE, fields.OWNER_NAME), (*EXTRACT, fields.OWNER_NAME)]
    return _compare(snapshot, CheckKey.OWNER_MATCH, "owner", sources, normalize_name)


def check_area(snapshot: CaseSnapshot) -> Finding:
    """Title area = land registry area, compared only within the same area type, in exact decimals."""
    sources = [(*TITLE, fields.AREA_M2), (*EXTRACT, fields.AREA_M2)]
    finding = _compare(snapshot, CheckKey.AREA_MATCH, fields.AREA_M2, sources, parse_area)
    title, extract = snapshot.document(*TITLE), snapshot.document(*EXTRACT)
    types = {
        _ref(*ref): doc.fields.get(fields.AREA_TYPE)
        for ref, doc in ((TITLE, title), (EXTRACT, extract))
        if doc is not None
    }
    known = {normalize_name(t) for t in types.values() if t}
    if len(known) > 1 and finding.status in (CheckStatus.CONFLICT, CheckStatus.PASSED):
        # 74.50 useful vs 80.10 built is not a conflict: a person has to look.
        return Finding(
            finding.check_key, CheckStatus.NEEDS_REVIEW, {**finding.details, "area_types": types}, finding.document_ids
        )
    return Finding(finding.check_key, finding.status, {**finding.details, "area_types": types}, finding.document_ids)


def check_cadastral(snapshot: CaseSnapshot) -> Finding:
    sources = [(*TITLE, fields.CADASTRAL_NUMBER), (*EXTRACT, fields.CADASTRAL_NUMBER)]
    return _compare(snapshot, CheckKey.CADASTRAL_MATCH, fields.CADASTRAL_NUMBER, sources, normalize_cadastral)


def add_working_days(start: date, days: int) -> date:
    """Mon-Fri only. Public holidays are not counted (a demo simplification, docs/decisions.md)."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


def add_months(start: date, months: int) -> date:
    year, month = divmod(start.month - 1 + months, 12)
    year, month = start.year + year, month + 1
    return date(year, month, min(start.day, monthrange(year, month)[1]))


def valid_until(kind: ValidityKind, amount: int | None, doc: DocView) -> date:
    """The last day the document is valid. Raises KeyError if the date wasn't read, ValueError if unreadable."""
    if kind == ValidityKind.EXPIRY_DATE:
        return date.fromisoformat(doc.fields[fields.EXPIRY_DATE])
    issued = date.fromisoformat(doc.fields[fields.ISSUE_DATE])
    n = amount or 0
    match kind:
        case ValidityKind.WORKING_DAYS:
            return add_working_days(issued, n)
        case ValidityKind.DAYS:
            return issued + timedelta(days=n)
        case ValidityKind.MONTHS:
            return add_months(issued, n)
        case ValidityKind.YEARS:
            return add_months(issued, 12 * n)
        case _:
            raise ValueError(f"no validity period: {kind}")


def check_expiry(snapshot: CaseSnapshot) -> Finding:
    """Every uploaded document with a validity period is still valid on the appointment date."""
    if snapshot.appointment_on is None:
        return Finding(CheckKey.EXPIRY, CheckStatus.MISSING, {"missing": ["appointment date"]}, ())
    expired, missing, unreadable, read = [], [], [], []
    for req in snapshot.requirements:
        # Every uploaded document, whether or not its row applies: an expired upload is never hidden.
        doc = snapshot.document(req.doc_type, req.from_party)
        if req.validity_kind == ValidityKind.NONE or doc is None or doc.id in read:
            continue  # a missing document is the completeness check's finding
        read.append(doc.id)
        ref = _ref(req.doc_type, req.from_party)
        try:
            until = valid_until(req.validity_kind, req.validity_amount, doc)
        except KeyError as error:
            missing.append(f"{ref}:{error.args[0]}")
            continue
        except ValueError:
            unreadable.append(ref)
            continue
        if until < snapshot.appointment_on:
            expired.append({"document": ref, "valid_until": until.isoformat()})
    status = _status(bool(expired), bool(missing), bool(unreadable))
    details = {
        "appointment_on": snapshot.appointment_on.isoformat(),
        "expired": expired,
        "missing": missing,
        "unreadable": unreadable,
    }
    return Finding(CheckKey.EXPIRY, status, details, tuple(read))


def check_marriage(snapshot: CaseSnapshot) -> Finding:
    """A married party may need the spouse's consent: flagged for the notary, never decided here."""
    answers = {party: answer(snapshot.facts, party, "married") for party in ("seller", "buyer")}
    married = [party for party, value in answers.items() if value]
    unanswered = [party for party, value in answers.items() if value is None]
    details = {
        "married": married,
        "unanswered": unanswered,
        "acquired_during_marriage": answer(snapshot.facts, "property", "acquired_during_marriage"),
    }
    status = _status(False, bool(unanswered), bool(married))
    return Finding(CheckKey.MARRIAGE, status, details, ())


NO_MORTGAGE = {"no", "nu", "false", "none", "fara", "0"}


def check_mortgage(snapshot: CaseSnapshot) -> Finding:
    """A mortgage on the land registry extract (or declared by the seller) needs the bank's consent: sent to the
    notary."""
    declared = answer(snapshot.facts, "property", "mortgage") is True
    extract = snapshot.document(*EXTRACT)
    raw = (extract.fields.get(fields.MORTGAGE) or "").strip() or None if extract else None
    details = {"declared": declared, "on_extract": raw}
    read = (extract.id,) if extract else ()
    if raw is None:
        missing = _ref(*EXTRACT) if extract is None else f"{_ref(*EXTRACT)}:{fields.MORTGAGE}"
        status = CheckStatus.NEEDS_REVIEW if declared else CheckStatus.MISSING
        return Finding(CheckKey.MORTGAGE, status, {**details, "missing": [missing]}, read)
    value = normalize_name(raw)
    # Anything that isn't a clear "no" (including the mortgage's own text) goes to the notary.
    status = CheckStatus.PASSED if value in NO_MORTGAGE and not declared else CheckStatus.NEEDS_REVIEW
    return Finding(CheckKey.MORTGAGE, status, details, read)


CHECKS = (
    check_completeness,
    check_owner,
    check_area,
    check_cadastral,
    check_expiry,
    check_marriage,
    check_mortgage,
)


def run_all(snapshot: CaseSnapshot) -> list[Finding]:
    return [check(snapshot) for check in CHECKS]
