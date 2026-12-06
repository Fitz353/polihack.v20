"""Builds A2UI 1.0 messages from our component catalog (frontend/src/a2ui/catalog.tsx).

The contract is contracts/a2ui-catalog.json; tests/test_a2ui.py checks every builder against it. The office agent
sends these through AG-UI; the user's clicks come back as A2UI actions named here (approve, reject, ...).
"""

from datetime import datetime
from typing import Any, Literal

CATALOG_ID = "https://notarly.local/a2ui/catalog/v1.json"
VERSION = "1.0"

type Component = dict[str, Any]
type Message = dict[str, Any]


def event(name: str, **context: Any) -> dict[str, Any]:
    """An action that reaches the agent with its context. Ids go in as literals, never as data paths."""
    return {"event": {"name": name, "context": context}}


def create_surface(surface_id: str) -> Message:
    return {"version": VERSION, "createSurface": {"surfaceId": surface_id, "catalogId": CATALOG_ID}}


def update_components(surface_id: str, components: list[Component]) -> Message:
    """The first component must have id "root"."""
    return {"version": VERSION, "updateComponents": {"surfaceId": surface_id, "components": components}}


def update_data_model(surface_id: str, value: dict[str, Any], path: str = "/") -> Message:
    return {"version": VERSION, "updateDataModel": {"surfaceId": surface_id, "path": path, "value": value}}


def source(
    document: str, page: int | None = None, quote: str | None = None, document_id: int | None = None
) -> dict[str, Any]:
    values = {"document": document, "documentId": document_id, "page": page, "quote": quote}
    return {k: v for k, v in values.items() if v is not None}


def stack(id: str, children: list[str], title: str | None = None) -> Component:
    component: Component = {"id": id, "component": "Stack", "children": children}
    if title is not None:
        component["title"] = title
    return component


def _iso(moment: datetime) -> str:
    """With its offset: without one, the browser would read it in its own time zone."""
    if moment.tzinfo is None:
        raise ValueError(f"{moment} has no time zone")
    return moment.isoformat()


def slot_picker(id: str, slots: list[datetime], booking_ref: str, selected_path: str = "/slot") -> Component:
    """The chosen slot is written to selected_path and sent with the "book" action."""
    return {
        "id": id,
        "component": "SlotPicker",
        "slots": [_iso(slot) for slot in slots],
        "selected": {"@path": selected_path},
        "onPick": event("book", booking_ref=booking_ref, slot={"@path": selected_path}),
    }


def case_field(
    id: str,
    field_id: int,
    label: str,
    value: str,
    status: Literal["unconfirmed", "confirmed", "out_of_date"],
    sources: list[dict[str, Any]],
    flag: Literal["conflict", "needs_review", "missing"] | None = None,
) -> Component:
    component: Component = {
        "id": id,
        "component": "CaseField",
        "label": label,
        "value": value,
        "status": status,
        "sources": sources,
        "onConfirm": event("confirm_field", field_id=field_id),
    }
    if flag is not None:
        component["flag"] = flag
    return component


def confirm_clean_fields(id: str, case_id: int, count: int) -> Component:
    """One click for every field with the same value in two documents and no conflict (product.md 3, step 6)."""
    return {
        "id": id,
        "component": "ConfirmCleanFields",
        "count": count,
        "onConfirmAll": event("confirm_clean_fields", case_id=case_id),
    }


def conflict_comparison(
    id: str, field_id: int, label: str, left: dict[str, Any], right: dict[str, Any], request_ref: str
) -> Component:
    """left and right: source(...) plus a "value". The notary picks one, or asks for the document again."""
    return {
        "id": id,
        "component": "ConflictComparison",
        "label": label,
        "left": left,
        "right": right,
        "onPickLeft": event("pick_value", field_id=field_id, value=left["value"]),
        "onPickRight": event("pick_value", field_id=field_id, value=right["value"]),
        "onRequestDocument": event("request_document", ref=request_ref),
    }


def upload_request(id: str, request_id: int, document: str, reason: str, due_at: datetime | None = None) -> Component:
    component: Component = {
        "id": id,
        "component": "UploadRequest",
        "document": document,
        "reason": reason,
        "onUpload": event("upload", request_id=request_id),
    }
    if due_at is not None:
        component["dueAt"] = _iso(due_at)
    return component


def approval_card(
    id: str, call_id: str, summary: str, args: dict[str, Any], comment_path: str | None = None
) -> Component:
    """call_id is the ADK confirmation's function call id: the answer resumes that paused call.

    With comment_path, the card asks for a comment and sends it with a rejection (send back with a comment).
    """
    reject_context: dict[str, Any] = {"call_id": call_id}
    component: Component = {"id": id, "component": "ApprovalCard", "summary": summary, "args": args}
    if comment_path is not None:
        component["comment"] = {"@path": comment_path}
        reject_context["comment"] = {"@path": comment_path}
    component["onApprove"] = event("approve", call_id=call_id)
    component["onReject"] = event("reject", **reject_context)
    return component
