"""Agent 2's door into the backend: its service token plus the client it acts for, and never more than that client."""

import pytest
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import AgentAction, CaseFile, DocRequest
from app.models.enums import Actor, Approval, DocParty, RequestKind
from tests.conftest import user

TOKEN = "test-service-token"


@pytest.fixture
def token(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(settings, "agent2_service_token", SecretStr(TOKEN))
    return TOKEN


def as_assistant(user_id: int, token: str = TOKEN) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "X-On-Behalf-Of": str(user_id)}


@pytest.fixture
async def open_request(db: AsyncSession, case: CaseFile, parties: dict[str, int]) -> DocRequest:
    row = DocRequest(
        case_id=case.id,
        to_user_id=parties["seller"],
        created_by_actor=Actor.OFFICE_AGENT,
        kind=RequestKind.CLARIFICATION,
        message="Are you married?",
    )
    db.add(row)
    await db.commit()
    return row


async def test_without_a_configured_token_nobody_gets_in(
    api: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    parties: dict[str, int],
) -> None:
    monkeypatch.setattr(settings, "agent2_service_token", None)
    response = await api.get("/api/assistant/requests", headers=as_assistant(parties["seller"], ""))
    assert response.status_code == 401


async def test_a_missing_or_wrong_token_is_refused(api: AsyncClient, token: str, parties: dict[str, int]) -> None:
    assert (
        await api.get("/api/assistant/requests", headers={"X-On-Behalf-Of": str(parties["seller"])})
    ).status_code == 401
    wrong = await api.get("/api/assistant/requests", headers=as_assistant(parties["seller"], "not-it"))
    assert wrong.status_code == 401


async def test_it_acts_only_for_a_seller_or_a_buyer(
    api: AsyncClient, db: AsyncSession, token: str, case: CaseFile
) -> None:
    notary = await user(db, "notary")
    assert (await api.get("/api/assistant/requests", headers=as_assistant(notary.id))).status_code == 403
    assert (await api.get("/api/assistant/requests", headers=as_assistant(999_999))).status_code == 403
    assert (await api.get("/api/assistant/requests", headers={"Authorization": f"Bearer {token}"})).status_code == 403


async def test_it_sees_only_its_clients_open_requests_and_checklist(
    api: AsyncClient,
    token: str,
    case: CaseFile,
    parties: dict[str, int],
    open_request: DocRequest,
) -> None:
    # the demo seller and buyer are also in the seed's demo case, which may hold requests: look at this case only
    seller = await api.get("/api/assistant/requests", headers=as_assistant(parties["seller"]))
    assert [r["id"] for r in seller.json() if r["case_id"] == case.id] == [open_request.id]
    buyer = await api.get("/api/assistant/requests", headers=as_assistant(parties["buyer"]))
    assert [r for r in buyer.json() if r["case_id"] == case.id] == []

    checklist = (await api.get("/api/assistant/checklist", headers=as_assistant(parties["seller"]))).json()
    ours = [c for c in checklist if c["case_id"] == case.id]  # the seed's demo case has the same seller
    sides = {item["from_party"] for c in checklist for item in c["items"]}
    assert len(ours) == 1 and ours[0]["case_number"] == case.number
    assert sides and sides <= {DocParty.SELLER, DocParty.SELLER_SPOUSE}


async def test_an_answer_needs_the_clients_ok_and_is_logged(
    api: AsyncClient,
    db: AsyncSession,
    token: str,
    parties: dict[str, int],
    open_request: DocRequest,
) -> None:
    url = f"/api/assistant/requests/{open_request.id}/answer"
    refused = await api.post(url, json={"answer_text": "No"}, headers=as_assistant(parties["seller"]))
    assert refused.status_code == 403 and "approval" in refused.json()["detail"]
    other_client = await api.post(
        url, json={"answer_text": "No", "approved": True}, headers=as_assistant(parties["buyer"])
    )
    assert other_client.status_code == 404

    answered = await api.post(
        url, json={"answer_text": "No", "approved": True}, headers=as_assistant(parties["seller"])
    )
    assert answered.status_code == 200 and answered.json()["status"] == "answered"

    actions = list(
        await db.scalars(select(AgentAction).where(AgentAction.tool == "answer_request").order_by(AgentAction.id))
    )
    assert [(a.actor, a.on_behalf_of_user_id, a.approval, a.error is None) for a in actions] == [
        (Actor.CLIENT_ASSISTANT, parties["seller"], Approval.PENDING, False),
        (Actor.CLIENT_ASSISTANT, parties["buyer"], Approval.APPROVED, False),
        (Actor.CLIENT_ASSISTANT, parties["seller"], Approval.APPROVED, True),
    ]
    assert actions[0].case_id == actions[2].case_id == open_request.case_id
    assert actions[1].case_id is None  # not the buyer's request: not linked to the case


async def test_it_reads_the_free_slots_for_its_client(
    api: AsyncClient, db: AsyncSession, token: str, parties: dict[str, int]
) -> None:
    from datetime import date, timedelta

    start = date.today() + timedelta(days=7)
    end = start + timedelta(days=6)
    params = {"start": start.isoformat(), "end": end.isoformat()}

    response = await api.get("/api/assistant/slots", params=params, headers=as_assistant(parties["buyer"], token))

    assert response.status_code == 200, response.text
    assert len(response.json()) > 0  # a full working week ahead has free hours
    row = await db.scalar(select(AgentAction).where(AgentAction.tool == "free_slots").order_by(AgentAction.id.desc()))
    assert row is not None and row.actor == Actor.CLIENT_ASSISTANT and row.on_behalf_of_user_id == parties["buyer"]

    bad = {"start": end.isoformat(), "end": start.isoformat()}
    refused = await api.get("/api/assistant/slots", params=bad, headers=as_assistant(parties["buyer"], token))
    assert refused.status_code == 400
