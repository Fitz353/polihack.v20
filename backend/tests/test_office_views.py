"""What the office agent shows in the chat as A2UI (the case form, the conflicts) and its list of upcoming cases,
built from the case's real rows and checked against the frontend's catalog contract."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import office_agent
from app.models import AppUser, CaseFile
from app.models.enums import Actor, DocParty, DocType, Role
from app.services import checks, fields
from tests.conftest import add_doc, user
from tests.test_a2ui import CATALOG


@pytest.fixture
def tool_context(db: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> Any:
    @asynccontextmanager
    async def test_session() -> AsyncIterator[AsyncSession]:
        yield db

    monkeypatch.setattr(office_agent, "open_session", test_session)
    return SimpleNamespace(state={}, session=SimpleNamespace(id="thread-1"), function_call_id="call-7")


async def as_notary(db: AsyncSession, tool_context: Any, username: str = "notary") -> None:
    tool_context.state[office_agent.USER_KEY] = (await user(db, username)).id


async def late_title(db: AsyncSession, case: CaseFile) -> tuple[int, int]:
    """The demo's conflict: the title says 68.20 m², the land registry extract 74,50 mp. Names agree."""
    title = await add_doc(
        db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, owner__full_name="Andrei Popa", property__area_m2="68.20"
    )
    extract = await add_doc(
        db,
        case,
        DocType.LAND_REGISTRY_EXTRACT,
        DocParty.OFFICE,
        owner__full_name="ANDREI POPA",
        property__area_m2="74,50 mp",
    )
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), case_id=case.id)
    return title.id, extract.id


def components(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The surface's components by id, each checked against the catalog contract."""
    created, updated, _data = result["a2ui"]
    assert created["createSurface"]["surfaceId"] == "call-7" == updated["updateComponents"]["surfaceId"]
    found = {c["id"]: c for c in updated["updateComponents"]["components"]}
    for component in found.values():
        assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", component["id"]), "A2UI ids are identifiers (UAX #31)"
        schema = CATALOG["components"][component["component"]]
        assert set(component) - {"id"} <= set(schema["properties"])
        assert set(schema["required"]) <= set(component)
    assert found["root"]["children"] == [c for c in found if c != "root"]
    return found


async def test_the_conflict_shows_both_values_with_their_documents(
    db: AsyncSession, case: CaseFile, tool_context: Any
) -> None:
    await as_notary(db, tool_context)
    title_id, extract_id = await late_title(db, case)

    result = await office_agent.show_conflicts(case.id, tool_context)

    [conflict] = [c for c in components(result).values() if c["component"] == "ConflictComparison"]
    assert conflict["label"] == "property.area_m2"
    sides = {
        conflict["left"]["documentId"]: conflict["left"]["value"],
        conflict["right"]["documentId"]: conflict["right"]["value"],
    }
    assert sides == {title_id: "68.20", extract_id: "74,50 mp"}
    assert conflict["onPickLeft"]["event"]["context"]["value"] == conflict["left"]["value"]
    assert "1 conflicts" in result["summary"] and "property.area_m2" in result["summary"]


async def test_no_conflict_means_no_surface(db: AsyncSession, case: CaseFile, tool_context: Any) -> None:
    await as_notary(db, tool_context)
    await add_doc(db, case, DocType.PROPERTY_TITLE, DocParty.SELLER, property__area_m2="74.50")
    await add_doc(db, case, DocType.LAND_REGISTRY_EXTRACT, DocParty.OFFICE, property__area_m2="74,50 mp")
    await checks.run_checks(db, actor=Actor.OFFICE_AGENT, user=await user(db, "notary"), case_id=case.id)

    assert await office_agent.show_conflicts(case.id, tool_context) == {
        "summary": "No conflicts: every field's documents agree."
    }


async def test_the_case_form_offers_confirm_all_and_flags_the_rest(
    db: AsyncSession, case: CaseFile, tool_context: Any
) -> None:
    await as_notary(db, tool_context)
    await late_title(db, case)

    shown = components(await office_agent.show_case_form(case.id, tool_context))

    assert shown["clean"]["count"] == 1  # the owner's name: two documents, one value
    flagged = {c["label"]: c["flag"] for c in shown.values() if c["component"] == "CaseField"}
    assert flagged == {"property.area_m2": "conflict"}


async def test_another_notarys_case_is_refused(db: AsyncSession, case: CaseFile, tool_context: Any) -> None:
    db.add(AppUser(username="notary-b", display_name="Other notary", role=Role.NOTARY))
    await db.commit()
    await as_notary(db, tool_context, "notary-b")
    case_id = case.id  # read now: the refused call rolls back, which expires loaded rows

    for show in (office_agent.show_case_form, office_agent.show_conflicts):
        result = await show(case_id, tool_context)
        assert "error" in result and "a2ui" not in result


async def test_upcoming_cases_are_the_notarys_own_with_their_reason(
    db: AsyncSession, case: CaseFile, tool_context: Any
) -> None:
    await as_notary(db, tool_context)
    listed = (await office_agent.list_upcoming_cases(tool_context))["cases"]
    mine = [c for c in listed if c["id"] == case.id]
    assert len(mine) == 1 and mine[0]["number"] == "TEST-1" and mine[0]["reason"]


async def test_a_conflict_the_notary_resolved_is_not_shown_again(
    db: AsyncSession, case: CaseFile, tool_context: Any
) -> None:
    await as_notary(db, tool_context)
    await late_title(db, case)
    notary = await user(db, "notary")
    [area] = [
        f
        for f in await fields.list_fields(db, actor=Actor.NOTARY, user=notary, case_id=case.id)
        if f.field_key == "property.area_m2"
    ]
    await fields.confirm_field(db, actor=Actor.NOTARY, user=notary, field_id=area.id, value="68.20")

    assert "a2ui" not in await office_agent.show_conflicts(case.id, tool_context)


async def test_the_comparison_app_opens_for_a_case_with_a_conflict(
    db: AsyncSession, case: CaseFile, tool_context: Any
) -> None:
    await late_title(db, case)
    await as_notary(db, tool_context)

    result = await office_agent.open_document_comparison(case.id, tool_context)

    assert result["mcp_app"] == {"tool": "compare_documents", "arguments": {"case_id": case.id}}
    assert "1 field(s) disagree (property.area_m2)" in result["summary"]
