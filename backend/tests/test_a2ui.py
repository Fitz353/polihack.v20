import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app import a2ui

CATALOG = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts" / "a2ui-catalog.json").read_text(encoding="utf-8")
)
WHEN = datetime(2026, 12, 7, 9, tzinfo=UTC)

BUILT = [
    a2ui.stack("root", ["a"], title="Case 14"),
    a2ui.slot_picker("slots", [WHEN], booking_ref="b1"),
    a2ui.case_field(
        "f", 3, "Area", "74.50 m²", "unconfirmed", [a2ui.source("Property title", 2, "74,50 mp")], flag="conflict"
    ),
    a2ui.confirm_clean_fields("clean", 14, 9),
    a2ui.conflict_comparison(
        "c",
        3,
        "Area",
        {**a2ui.source("Property title", 2), "value": "74.50 m²"},
        {**a2ui.source("Land registry extract"), "value": "68.20 m²"},
        request_ref="area",
    ),
    a2ui.upload_request("u", 5, "ID card", "The photo is unreadable.", due_at=WHEN),
    a2ui.approval_card("ap", "adk-1", "Ask the seller for a clearer ID photo.", {"case_id": 14}, "/comment"),
]


def test_times_without_a_time_zone_are_refused() -> None:
    with pytest.raises(ValueError, match="no time zone"):
        a2ui.slot_picker("s", [datetime(2026, 12, 7, 9)], booking_ref="b1")


def test_the_catalog_is_ours() -> None:
    assert CATALOG["catalogId"] == a2ui.CATALOG_ID
    assert CATALOG["protocolVersion"] == a2ui.VERSION


@pytest.mark.parametrize("component", BUILT, ids=lambda c: c["component"])
def test_builders_match_the_frontend_catalog(component: dict[str, Any]) -> None:
    schema = CATALOG["components"][component["component"]]
    props = set(component) - {"id"}

    assert props <= set(schema["properties"]), "a prop the frontend doesn't know"
    assert set(schema["required"]) <= props, "a required prop is missing"


def test_every_catalog_component_has_a_builder() -> None:
    assert {c["component"] for c in BUILT} == set(CATALOG["components"])


def test_a_surface_is_three_messages() -> None:
    messages = [
        a2ui.create_surface("s1"),
        a2ui.update_components("s1", [a2ui.stack("root", [])]),
        a2ui.update_data_model("s1", {"slot": None}),
    ]

    assert [next(k for k in m if k != "version") for m in messages] == [
        "createSurface",
        "updateComponents",
        "updateDataModel",
    ]
    assert messages[0]["createSurface"]["catalogId"] == a2ui.CATALOG_ID
