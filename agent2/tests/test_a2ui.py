"""Agent 2's A2UI builders match the shared catalog, like backend/tests/test_a2ui.py."""

import json
from pathlib import Path
from typing import Any

import pytest

from app import a2ui

CATALOG = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts" / "a2ui-catalog.json").read_text(encoding="utf-8")
)
BUILT = [
    a2ui.slot_picker("slots", ["2026-12-07T09:00:00+02:00"], "apartment"),
    a2ui.stack("root", ["u"], title="Open requests"),
    a2ui.upload_request("u", 5, 14, "id_card", "The photo is unreadable.", due_at="2026-12-07T09:00:00+00:00"),
]


def test_the_catalog_is_the_same() -> None:
    assert (CATALOG["catalogId"], CATALOG["protocolVersion"]) == (a2ui.CATALOG_ID, a2ui.VERSION)


@pytest.mark.parametrize("component", BUILT, ids=lambda c: c["component"])
def test_builders_match_the_catalog(component: dict[str, Any]) -> None:
    schema = CATALOG["components"][component["component"]]
    props = set(component) - {"id"}
    assert props <= set(schema["properties"]) and set(schema["required"]) <= props
