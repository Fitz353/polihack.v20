"""The A2UI 1.0 messages agent 2 shows its client, from the shared catalog (frontend/src/a2ui/catalog.tsx).

Same builders and contract as backend/app/a2ui.py (contracts/a2ui-catalog.json; tests/test_a2ui.py checks them).
A tool that shows something returns {"summary", "a2ui"}: the model reads the summary, the client's chat renders
the messages (docs/decisions.md, A2UI transport rule). The client's own clicks (upload) go to the backend from
the browser as the logged-in client, never through the model.
"""

from typing import Any

CATALOG_ID = "https://notarly.local/a2ui/catalog/v1.json"
VERSION = "1.0"

type Component = dict[str, Any]
type Message = dict[str, Any]


def event(name: str, **context: Any) -> dict[str, Any]:
    return {"event": {"name": name, "context": context}}


def create_surface(surface_id: str) -> Message:
    return {"version": VERSION, "createSurface": {"surfaceId": surface_id, "catalogId": CATALOG_ID}}


def update_components(surface_id: str, components: list[Component]) -> Message:
    """The first component must have id "root"."""
    return {"version": VERSION, "updateComponents": {"surfaceId": surface_id, "components": components}}


def update_data_model(surface_id: str, value: dict[str, Any], path: str = "/") -> Message:
    return {"version": VERSION, "updateDataModel": {"surfaceId": surface_id, "path": path, "value": value}}


def stack(id: str, children: list[str], title: str | None = None) -> Component:
    component: Component = {"id": id, "component": "Stack", "children": children}
    if title is not None:
        component["title"] = title
    return component


def upload_request(
    id: str, request_id: int, case_id: int, doc_type: str, reason: str, due_at: str | None = None
) -> Component:
    """`document` is the doc type key (the chat translates it); `due_at` ISO 8601 with offset, as the backend sends.
    The upload action carries what the chat needs to upload the file and answer the request."""
    component: Component = {
        "id": id,
        "component": "UploadRequest",
        "document": doc_type,
        "reason": reason,
        "onUpload": event("upload", request_id=request_id, case_id=case_id, doc_type=doc_type),
    }
    if due_at is not None:
        component["dueAt"] = due_at
    return component


def slot_picker(id: str, slots: list[str], property_type: str, selected_path: str = "/slot") -> Component:
    """`slots` are ISO 8601 start times with their offset, as the backend sends them. The chosen one is written to
    selected_path and sent with the "book" action, which the client's chat turns into their own booking request."""
    return {
        "id": id,
        "component": "SlotPicker",
        "slots": slots,
        "selected": {"@path": selected_path},
        "onPick": event("book", slot={"@path": selected_path}, property_type=property_type),
    }
