"""One test per capability-table row and actor (TEAM_PLAN 9.1). EXPECTED is docs/product.md section 2."""

import pytest
from httpx import AsyncClient

from app.models.enums import Actor, Role
from app.policy import POLICY, Capability, PermissionDenied, Rule, check, rule_for

A, APPROVAL, USER, NO = Rule.ALLOWED, Rule.NEEDS_APPROVAL, Rule.USER_ONLY, Rule.DENIED
#                                notary seller buyer office client mcp
EXPECTED: dict[Capability, tuple[Rule, ...]] = {
    Capability.REQUEST_BOOKING: (NO, A, A, NO, A, NO),
    Capability.ACCEPT_BOOKING: (USER, NO, NO, NO, NO, NO),
    Capability.UPLOAD_DOCUMENT: (A, A, A, NO, A, NO),
    Capability.READ_DOCUMENTS: (A, A, A, A, A, A),
    Capability.RUN_CHECKS: (A, NO, NO, A, NO, A),
    Capability.CREATE_REQUEST: (A, NO, NO, A, NO, APPROVAL),
    Capability.ANSWER_FROM_UPLOADS: (NO, A, A, NO, A, NO),
    Capability.ANSWER_REQUEST: (NO, A, A, NO, APPROVAL, NO),
    Capability.CONFIRM_FIELDS: (USER, NO, NO, NO, NO, NO),
    Capability.DECIDE_LEGAL_QUESTION: (USER, NO, NO, NO, NO, NO),
    Capability.GENERATE_DRAFT: (A, NO, NO, A, NO, APPROVAL),
    Capability.APPROVE_DRAFT: (USER, NO, NO, NO, NO, NO),
}
ACTORS = list(Actor)
CASES = [(cap, actor, rules[i]) for cap, rules in EXPECTED.items() for i, actor in enumerate(ACTORS)]


def test_every_capability_is_in_the_table() -> None:
    assert set(EXPECTED) == set(Capability) == set(POLICY)


@pytest.mark.parametrize(("capability", "actor", "expected"), CASES, ids=lambda v: str(v))
def test_rule(capability: Capability, actor: Actor, expected: Rule) -> None:
    assert rule_for(actor, capability) == expected


@pytest.mark.parametrize(("capability", "actor", "expected"), CASES, ids=lambda v: str(v))
def test_check_enforces_the_rule(capability: Capability, actor: Actor, expected: Rule) -> None:
    is_agent = actor in {Actor.OFFICE_AGENT, Actor.CLIENT_ASSISTANT, Actor.MCP_AGENT}
    # The users these agents act for in the app: the office agent for the notary, an assistant for its client.
    user = {Actor.OFFICE_AGENT: Role.NOTARY, Actor.CLIENT_ASSISTANT: Role.SELLER}.get(actor)
    if expected == A or (expected == USER and not is_agent):
        check(actor, capability, user)
    else:
        with pytest.raises(PermissionDenied):
            check(actor, capability, user)


def test_an_approved_call_goes_through() -> None:
    check(Actor.CLIENT_ASSISTANT, Capability.ANSWER_REQUEST, Role.SELLER, approved=True)


def test_an_agent_that_acts_for_no_user_is_refused() -> None:
    with pytest.raises(PermissionDenied, match="acts for no user"):
        check(Actor.OFFICE_AGENT, Capability.READ_DOCUMENTS)


def test_an_agent_never_gets_more_than_its_user() -> None:
    # The office agent may run checks, but not on behalf of a seller, who may not.
    assert rule_for(Actor.OFFICE_AGENT, Capability.RUN_CHECKS, on_behalf_of=Role.SELLER) == NO
    assert rule_for(Actor.OFFICE_AGENT, Capability.RUN_CHECKS, on_behalf_of=Role.NOTARY) == A


async def test_the_capability_table_is_served_from_the_policy(client: AsyncClient) -> None:
    response = await client.get("/api/capabilities")

    assert response.status_code == 200
    rows = {row["capability"]: row["rules"] for row in response.json()}
    assert rows["approve_draft"] == {
        a.value: r.value for a, r in zip(ACTORS, EXPECTED[Capability.APPROVE_DRAFT], strict=True)
    }
    assert len(rows) == len(Capability)
