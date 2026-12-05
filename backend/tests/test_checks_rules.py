"""The 7 checks as pure functions (docs/product.md 4), on the demo case: a married seller, one buyer, an
apartment, appointment on a Monday. No database."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.checks import CaseSnapshot, DocView, RequirementView, applies, run_all
from app.checks import fields as f
from app.checks.rules import (
    add_months,
    add_working_days,
    check_area,
    check_cadastral,
    check_completeness,
    check_expiry,
    check_marriage,
    check_mortgage,
    check_owner,
    normalize_name,
    parse_area,
)
from app.models.enums import CheckKey, CheckStatus, Condition, DocParty, DocType, PropertyType
from app.seed import APARTMENT_SALE

DT, P, S = DocType, DocParty, CheckStatus
REQUIREMENTS = tuple(RequirementView(*row) for row in APARTMENT_SALE)
APPOINTMENT = date(2026, 12, 7)  # a Monday
DEMO_FACTS = {"seller": {"married": True}, "buyer": {"married": False, "divorced": False}}
UNMARRIED = {party: {"married": False, "divorced": False} for party in ("seller", "buyer")}


def doc(doc_id: int, doc_type: DocType, party: DocParty, **values: str) -> DocView:
    return DocView(doc_id, doc_type, party, {k.replace("__", "."): v for k, v in values.items()})


def demo_docs() -> dict[tuple[DocType, DocParty], DocView]:
    """Every must-have document of the demo case, all consistent and valid."""
    docs = [
        doc(1, DT.ID_CARD, P.SELLER, holder__full_name="Andrei Popa", document__expiry_date="2030-01-01"),
        doc(2, DT.ID_CARD, P.BUYER, holder__full_name="Maria Dumitru", document__expiry_date="2031-05-01"),
        doc(3, DT.ID_CARD, P.SELLER_SPOUSE, holder__full_name="Ioana Popa", document__expiry_date="2029-03-01"),
        doc(
            4,
            DT.PROPERTY_TITLE,
            P.SELLER,
            owner__full_name="ANDREI  POPA",
            property__area_m2="74,50 m²",
            property__area_type="useful",
            property__cadastral_number="123 456",
        ),
        doc(
            5,
            DT.LAND_REGISTRY_EXTRACT,
            P.OFFICE,
            owner__full_name="Andrei Popa",
            property__area_m2="74.5",
            property__area_type="Useful",
            property__cadastral_number="123456",
            property__mortgage="nu",
            document__issue_date="2026-11-30",
        ),
        doc(6, DT.FISCAL_CERTIFICATE, P.OFFICE),
        doc(7, DT.ENERGY_CERTIFICATE, P.SELLER, document__issue_date="2020-06-01"),
        doc(8, DT.MARRIAGE_CERTIFICATE, P.SELLER),
    ]
    return {(d.doc_type, d.party): d for d in docs}


def snapshot(docs: dict | None = None, facts: dict | None = None, appointment: date | None = APPOINTMENT):
    return CaseSnapshot(
        property_type=PropertyType.APARTMENT,
        facts=facts if facts is not None else DEMO_FACTS,
        appointment_on=appointment,
        requirements=REQUIREMENTS,
        documents=tuple((docs if docs is not None else demo_docs()).values()),
    )


def with_field(key: tuple[DocType, DocParty], field: str, value: str | None) -> dict:
    docs = demo_docs()
    values = dict(docs[key].fields)
    if value is None:
        values.pop(field)
    else:
        values[field] = value
    docs[key] = replace(docs[key], fields=values)
    return docs


EXTRACT = (DT.LAND_REGISTRY_EXTRACT, P.OFFICE)
TITLE = (DT.PROPERTY_TITLE, P.SELLER)


def test_demo_case_before_the_late_document():
    results = {r.check_key: r.status for r in run_all(snapshot())}
    assert results == {
        CheckKey.COMPLETENESS: S.PASSED,
        CheckKey.OWNER_MATCH: S.PASSED,
        CheckKey.AREA_MATCH: S.PASSED,
        CheckKey.CADASTRAL_MATCH: S.PASSED,
        CheckKey.EXPIRY: S.PASSED,
        CheckKey.MARRIAGE: S.NEEDS_REVIEW,  # married seller: the notary decides
        CheckKey.MORTGAGE: S.PASSED,
    }


def test_the_late_document_conflict_74_50_vs_68_20():
    result = check_area(snapshot(with_field(EXTRACT, f.AREA_M2, "68.20")))
    assert result.status == S.CONFLICT
    assert result.details["values"] == {"seller.property_title": "74,50 m²", "office.land_registry_extract": "68.20"}
    assert result.document_ids == (4, 5)


@pytest.mark.parametrize(
    ("condition", "facts", "expected"),
    [
        (Condition.ALWAYS, {}, True),
        (Condition.MARRIED, {"seller": {"married": True}}, True),
        (Condition.MARRIED, {"seller": {"married": False}}, False),
        (Condition.MARRIED, {"seller": {"married": "yes"}}, None),  # only a real yes or no counts
        (Condition.MARRIED, {}, None),  # unanswered: never guessed
        (Condition.MARRIED_OR_DIVORCED, {"seller": {"married": False}}, None),
        (Condition.MARRIED_OR_DIVORCED, {"seller": {"married": False, "divorced": False}}, False),
        (Condition.MARRIED_OR_DIVORCED, {"seller": {"divorced": True}}, True),
        (Condition.ACQUIRED_DURING_MARRIAGE, {"property": {"acquired_during_marriage": True}}, True),
        (Condition.MORTGAGE, {"property": {"mortgage": False}}, False),
        (Condition.APARTMENT, {}, True),
    ],
)
def test_requirement_conditions(condition, facts, expected):
    req = replace(REQUIREMENTS[0], condition=condition)
    assert applies(req, facts, PropertyType.APARTMENT) is expected


def test_a_spouse_row_reads_the_principals_answers():
    spouse_id = next(r for r in REQUIREMENTS if r.from_party == P.SELLER_SPOUSE and r.doc_type == DT.ID_CARD)
    assert applies(spouse_id, {"seller": {"married": True}}, PropertyType.APARTMENT)
    assert not applies(spouse_id, {"buyer": {"married": True}}, PropertyType.APARTMENT)


def test_completeness_lists_what_is_missing():
    docs = demo_docs()
    del docs[(DT.FISCAL_CERTIFICATE, P.OFFICE)]
    result = check_completeness(snapshot(docs))
    assert result.status == S.MISSING
    assert result.details["missing"] == [{"doc_type": DT.FISCAL_CERTIFICATE, "party": P.OFFICE}]


def test_completeness_ignores_rows_that_dont_apply_and_later_documents():
    docs = demo_docs()
    del docs[(DT.ID_CARD, P.SELLER_SPOUSE)]
    del docs[(DT.MARRIAGE_CERTIFICATE, P.SELLER)]
    result = check_completeness(snapshot(docs, facts=UNMARRIED))  # no spouse ID, no marriage certificate
    assert result.status == S.PASSED


def test_completeness_stays_open_while_a_question_is_unanswered():
    docs = demo_docs()
    del docs[(DT.ID_CARD, P.SELLER_SPOUSE)]
    result = check_completeness(snapshot(docs, facts={"buyer": {"married": False, "divorced": False}}))
    assert result.status == S.MISSING
    assert {"doc_type": DT.ID_CARD, "party": P.SELLER_SPOUSE, "condition": Condition.MARRIED} in result.details[
        "unanswered"
    ]


def test_blank_values_are_missing_not_equal():
    docs = demo_docs()
    for key, field in (((DT.ID_CARD, P.SELLER), f.HOLDER_NAME), (TITLE, f.OWNER_NAME), (EXTRACT, f.OWNER_NAME)):
        docs[key] = replace(docs[key], fields={**docs[key].fields, field: "  "})
    assert check_owner(snapshot(docs)).status == S.MISSING


def test_owner_conflict_shows_every_value():
    result = check_owner(snapshot(with_field(TITLE, f.OWNER_NAME, "Ion Ionescu")))
    assert result.status == S.CONFLICT
    assert result.details["values"]["seller.property_title"] == "Ion Ionescu"
    assert result.document_ids == (1, 4, 5)


def test_names_ignore_case_spaces_and_diacritics():
    assert normalize_name("  Popa  Ştefan-Ţurcanu ") == normalize_name("POPA ștefan-țurcanu")


def test_a_check_never_passes_without_its_data():
    docs = demo_docs()
    del docs[EXTRACT]
    for check in (check_owner, check_area, check_cadastral):
        result = check(snapshot(docs))
        assert result.status == S.MISSING
        assert "office.land_registry_extract" in result.details["missing"]
    assert check_owner(snapshot(with_field(TITLE, f.OWNER_NAME, None))).status == S.MISSING


def test_an_unreadable_area_needs_review():
    assert check_area(snapshot(with_field(EXTRACT, f.AREA_M2, "about seventy"))).status == S.NEEDS_REVIEW


def test_different_area_types_need_review_not_conflict():
    docs = with_field(EXTRACT, f.AREA_M2, "80.10")
    docs[EXTRACT] = replace(docs[EXTRACT], fields={**docs[EXTRACT].fields, f.AREA_TYPE: "built"})
    assert check_area(snapshot(docs)).status == S.NEEDS_REVIEW


def test_areas_are_exact_decimals():
    assert parse_area("74,50 m²") == Decimal("74.5")
    assert parse_area("74.5 mp") != parse_area("74.51")


def test_cadastral_conflict():
    assert check_cadastral(snapshot(with_field(EXTRACT, f.CADASTRAL_NUMBER, "654321"))).status == S.CONFLICT


def test_land_registry_extract_expires_after_10_working_days():
    # Issued Monday 2026-11-23: valid through Monday 2026-12-07, so it fails for an appointment on 12-08.
    docs = with_field(EXTRACT, f.ISSUE_DATE, "2026-11-23")
    assert check_expiry(snapshot(docs)).status == S.PASSED
    result = check_expiry(snapshot(docs, appointment=date(2026, 12, 8)))
    assert result.status == S.CONFLICT
    assert result.details["expired"] == [{"document": "office.land_registry_extract", "valid_until": "2026-12-07"}]


def test_expired_id_card():
    docs = with_field((DT.ID_CARD, P.BUYER), f.EXPIRY_DATE, "2026-12-01")
    assert check_expiry(snapshot(docs)).status == S.CONFLICT


def test_an_expired_upload_counts_even_if_its_row_does_not_apply():
    docs = with_field((DT.ID_CARD, P.SELLER_SPOUSE), f.EXPIRY_DATE, "2026-01-01")
    assert check_expiry(snapshot(docs, facts=UNMARRIED)).status == S.CONFLICT


def test_expiry_needs_the_dates():
    assert check_expiry(snapshot(appointment=None)).status == S.MISSING
    assert check_expiry(snapshot(with_field(EXTRACT, f.ISSUE_DATE, None))).status == S.MISSING
    assert check_expiry(snapshot(with_field(EXTRACT, f.ISSUE_DATE, "30.11.2026"))).status == S.NEEDS_REVIEW


def test_date_helpers():
    assert add_working_days(date(2026, 12, 4), 1) == date(2026, 12, 7)  # Friday + 1 → Monday
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)


def test_marriage_is_flagged_never_decided():
    assert (
        check_marriage(snapshot(facts={"seller": {"married": False}, "buyer": {"married": True}})).status
        == S.NEEDS_REVIEW
    )
    assert check_marriage(snapshot(facts=UNMARRIED)).status == S.PASSED
    result = check_marriage(snapshot(facts={"seller": {"married": False}}))
    assert result.status == S.MISSING
    assert result.details["unanswered"] == ["buyer"]


@pytest.mark.parametrize(
    ("on_extract", "declared", "expected"),
    [
        ("nu", False, S.PASSED),
        ("Ipotecă în favoarea BCR", False, S.NEEDS_REVIEW),
        ("da", False, S.NEEDS_REVIEW),
        ("no", True, S.NEEDS_REVIEW),
        (None, False, S.MISSING),
        (None, True, S.NEEDS_REVIEW),
    ],
)
def test_mortgage(on_extract, declared, expected):
    facts = {"property": {"mortgage": declared}}
    assert check_mortgage(snapshot(with_field(EXTRACT, f.MORTGAGE, on_extract), facts=facts)).status == expected
