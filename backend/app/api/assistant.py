"""What agent 2, the client assistant, may do for its client (product.md 2). It calls with its service token and
the client's user id (app/api/deps.py: assistant_client); these endpoints call the same services as the client's
own screens, as Actor.CLIENT_ASSISTANT, so the policy and the case scoping apply. Each call is one agent_action
row. Owner: Vlad."""

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.agent.office_run import logged
from app.api.deps import AssistantClient
from app.db import SessionDep
from app.models import AppUser, DocRequest
from app.models.enums import Actor, Approval, RequestStatus
from app.schemas.assistant import AssistantAnswer, CaseChecklist
from app.schemas.case import Slot
from app.schemas.document import DocRequest as DocRequestOut
from app.schemas.document import DocRequestAnswer
from app.services import bookings, cases, requests

CLIENT = Actor.CLIENT_ASSISTANT
router = APIRouter(prefix="/assistant", tags=["client assistant"])
ACCESS: dict[int | str, dict[str, Any]] = {
    401: {"description": "Not the client assistant's service token"},
    403: {"description": "Not a seller or a buyer, or the policy refuses it (an answer needs the client's OK)"},
}


async def _open_requests(db: SessionDep, client: AppUser) -> list[DocRequestOut]:
    found = []
    for case in await cases.list_cases(db, user=client):
        listed = await requests.list_requests(db, actor=CLIENT, user=client, case_id=case.id)
        found += [r for r in listed if r.status == RequestStatus.OPEN]
    return found


@router.get("/requests", responses=ACCESS)
async def my_requests(db: SessionDep, client: AssistantClient) -> list[DocRequestOut]:
    """The client's open requests, in all their cases."""
    return await logged(
        db,
        tool="my_requests",
        args={},
        user=client,
        case_id=None,
        call=lambda: _open_requests(db, client),
        summary=lambda found: {"request_ids": [r.id for r in found]},
        actor=CLIENT,
    )


async def _checklists(db: SessionDep, client: AppUser) -> list[CaseChecklist]:
    return [
        CaseChecklist(
            case_id=case.id,
            case_number=case.number,
            items=await cases.checklist(db, actor=CLIENT, user=client, case_id=case.id),
        )
        for case in await cases.list_cases(db, user=client)
    ]


@router.get("/checklist", responses=ACCESS)
async def my_checklist(db: SessionDep, client: AssistantClient) -> list[CaseChecklist]:
    """Per case of the client: the documents their side brings, and which are missing or expired."""
    return await logged(
        db,
        tool="my_checklist",
        args={},
        user=client,
        case_id=None,
        call=lambda: _checklists(db, client),
        summary=lambda found: {
            "missing": {c.case_id: [i.doc_type for i in c.items if i.status != "uploaded"] for c in found}
        },
        actor=CLIENT,
    )


@router.post(
    "/requests/{request_id}/answer",
    responses={
        **ACCESS,
        400: {"description": "Not a valid answer; the detail says why"},
        404: {"description": "No such request for this client"},
    },
)
async def answer_request(
    request_id: int, body: AssistantAnswer, db: SessionDep, client: AssistantClient
) -> DocRequestOut:
    """Answers one of the client's requests. `approved` is true only after the client confirmed this answer in
    agent 2; without it the policy refuses (403)."""
    answer = DocRequestAnswer(answer_text=body.answer_text, answer_document_id=body.answer_document_id)
    request = await db.get(DocRequest, request_id)
    case_id = request.case_id if request is not None and request.to_user_id == client.id else None
    try:
        return await logged(
            db,
            tool="answer_request",
            args={"request_id": request_id, **answer.model_dump()},
            user=client,
            case_id=case_id,
            call=lambda: requests.answer_request(
                db, actor=CLIENT, user=client, request_id=request_id, answer=answer, approved=body.approved
            ),
            summary=lambda r: {"request_id": r.id, "status": r.status},
            actor=CLIENT,
            approval=Approval.APPROVED if body.approved else Approval.PENDING,
        )
    except requests.RequestRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error


@router.get("/slots", responses={**ACCESS, 400: {"description": "Bad range (max 31 days)"}})
async def free_slots(start: date, end: date, db: SessionDep, client: AssistantClient) -> list[Slot]:
    """Free 1-hour slots, as the client's own booking page sees them (read only: the client books themselves)."""
    try:
        return await logged(
            db,
            tool="free_slots",
            args={"start": start.isoformat(), "end": end.isoformat()},
            user=client,
            case_id=None,
            call=lambda: bookings.free_slots(db, start=start, end=end),
            summary=lambda found: {"slots": len(found)},
            actor=CLIENT,
        )
    except bookings.BookingRejected as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
