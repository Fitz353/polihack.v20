"""What the office agent shows in the chat, as A2UI (product.md 6): the case form and the conflicts, built from the
case's real rows with the contract-tested builders in app/a2ui.py.

Labels go out as keys (a field key, a document type), which the chat translates, so the same surface reads in
English and Romanian. The surface id is the tool call's id, so each tool result renders once, where it was called.
"""

from collections.abc import Iterable
from typing import Any

from app import a2ui
from app.models.enums import FieldStatus
from app.schemas.document import CaseField, Document, ExtractedField
from app.services.fields import normalized


def _source(read: ExtractedField, documents: dict[int, Document]) -> dict[str, Any]:
    document = documents.get(read.document_id)
    name = document.doc_type.value if document else f"document {read.document_id}"
    return a2ui.source(name, page=read.page, quote=read.quote, document_id=read.document_id)


def _key(field_key: str, value: str) -> object:
    try:
        return normalized(field_key, value)
    except ValueError:  # unreadable: compare as written
        return value


def differing(field: CaseField) -> tuple[ExtractedField, ExtractedField] | None:
    """The first two sources that read the field differently, or None."""
    first = field.sources[0] if field.sources else None
    for other in field.sources[1:]:
        if first is not None and _key(field.field_key, other.value) != _key(field.field_key, first.value):
            return first, other
    return None


def _surface(surface_id: str, components: list[a2ui.Component]) -> list[a2ui.Message]:
    return [
        a2ui.create_surface(surface_id),
        a2ui.update_components(surface_id, components),
        a2ui.update_data_model(surface_id, {}),
    ]


def case_form(surface_id: str, case_id: int, fields: list[CaseField], documents: Iterable[Document]) -> dict[str, Any]:
    """Confirm-all for the clean fields, and a card for each field the notary has to look at."""
    by_id = {d.id: d for d in documents}
    clean = [f for f in fields if f.clean and f.status == FieldStatus.UNCONFIRMED]
    review = [
        f for f in fields if f.status == FieldStatus.OUT_OF_DATE or (not f.clean and f.status != FieldStatus.CONFIRMED)
    ]
    components = [a2ui.confirm_clean_fields("clean", case_id, len(clean))]
    for field in review:
        flag = "conflict" if differing(field) else ("missing" if not field.sources else "needs_review")
        components.append(
            a2ui.case_field(
                f"field_{field.id}",
                field.id,
                field.field_key,
                field.value,
                field.status.value,
                [_source(s, by_id) for s in field.sources],
                flag=flag,
            )
        )
    root = a2ui.stack("root", [c["id"] for c in components])
    summary = (
        f"Shown: {len(clean)} clean fields to confirm at once, {len(review)} to review "
        f"({', '.join(f.field_key for f in review) or 'none'})."
    )
    return {"summary": summary, "a2ui": _surface(surface_id, [root, *components])}


def conflicts(surface_id: str, fields: list[CaseField], documents: Iterable[Document]) -> dict[str, Any]:
    """Each unconfirmed field whose documents disagree, side by side with page and quote; the notary picks one."""
    by_id = {d.id: d for d in documents}
    components: list[a2ui.Component] = []
    for field in fields:
        pair = differing(field)
        if pair is None or field.status == FieldStatus.CONFIRMED:  # confirmed: the notary already decided
            continue
        left, right = ({**_source(s, by_id), "value": s.value} for s in pair)
        components.append(
            a2ui.conflict_comparison(f"conflict_{field.id}", field.id, field.field_key, left, right, right["document"])
        )
    if not components:
        return {"summary": "No conflicts: every field's documents agree."}
    root = a2ui.stack("root", [c["id"] for c in components])
    names = ", ".join(c["label"] for c in components)
    return {
        "summary": f"Shown {len(components)} conflicts side by side: {names}.",
        "a2ui": _surface(surface_id, [root, *components]),
    }
