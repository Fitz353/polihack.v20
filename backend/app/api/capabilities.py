from fastapi import APIRouter

from app.models.enums import Actor
from app.policy import POLICY, Capability, Rule, rule_for
from app.schemas import Schema

router = APIRouter(tags=["capabilities"])


class CapabilityRow(Schema):
    capability: Capability
    rules: dict[Actor, Rule]


@router.get("/capabilities")
async def capabilities() -> list[CapabilityRow]:
    """The capability table, generated from the permission policy (shown on a page in the app)."""
    return [CapabilityRow(capability=c, rules={a: rule_for(a, c) for a in Actor}) for c in POLICY]
