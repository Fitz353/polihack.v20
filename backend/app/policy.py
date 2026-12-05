"""The permission policy: who may do what (TEAM_PLAN 3.3 rule 2). The capability table in the app and in
docs/product.md is generated from POLICY, so the two can't disagree.

Services call check() before acting, whichever door the call came through (REST, agent tool, A2A, MCP).
Scope (own case, own client) is checked by the service on top of the rule here.
"""

from enum import StrEnum

from app.models.enums import Actor, Role


class Capability(StrEnum):
    REQUEST_BOOKING = "request_booking"
    ACCEPT_BOOKING = "accept_booking"
    UPLOAD_DOCUMENT = "upload_document"
    READ_DOCUMENTS = "read_documents"
    RUN_CHECKS = "run_checks"
    CREATE_REQUEST = "create_request"
    ANSWER_FROM_UPLOADS = "answer_from_uploads"
    ANSWER_REQUEST = "answer_request"
    CONFIRM_FIELDS = "confirm_fields"
    DECIDE_LEGAL_QUESTION = "decide_legal_question"
    GENERATE_DRAFT = "generate_draft"
    APPROVE_DRAFT = "approve_draft"


class Rule(StrEnum):
    ALLOWED = "allowed"
    NEEDS_APPROVAL = "needs_approval"  # an agent may, after the user it acts for approves this call
    USER_ONLY = "user_only"  # a human does it in the UI; no agent, ever
    DENIED = "denied"


A, APPROVAL, USER, NO = Rule.ALLOWED, Rule.NEEDS_APPROVAL, Rule.USER_ONLY, Rule.DENIED
NOTARY, SELLER, BUYER = Actor.NOTARY, Actor.SELLER, Actor.BUYER
OFFICE, CLIENT, MCP = Actor.OFFICE_AGENT, Actor.CLIENT_ASSISTANT, Actor.MCP_AGENT

# docs/product.md section 2. A missing actor is DENIED. Outside agents over MCP: reads, and writes with approval.
POLICY: dict[Capability, dict[Actor, Rule]] = {
    Capability.REQUEST_BOOKING: {SELLER: A, BUYER: A, CLIENT: A},
    Capability.ACCEPT_BOOKING: {NOTARY: USER},
    Capability.UPLOAD_DOCUMENT: {NOTARY: A, SELLER: A, BUYER: A, CLIENT: A},
    Capability.READ_DOCUMENTS: {NOTARY: A, SELLER: A, BUYER: A, OFFICE: A, CLIENT: A, MCP: A},
    Capability.RUN_CHECKS: {NOTARY: A, OFFICE: A, MCP: A},
    Capability.CREATE_REQUEST: {NOTARY: A, OFFICE: A, MCP: APPROVAL},
    # Facts its client already uploaded: on its own. Anything new or personal: only with the client's OK.
    Capability.ANSWER_FROM_UPLOADS: {SELLER: A, BUYER: A, CLIENT: A},
    Capability.ANSWER_REQUEST: {SELLER: A, BUYER: A, CLIENT: APPROVAL},
    Capability.CONFIRM_FIELDS: {NOTARY: USER},
    Capability.DECIDE_LEGAL_QUESTION: {NOTARY: USER},
    Capability.GENERATE_DRAFT: {NOTARY: A, OFFICE: A, MCP: APPROVAL},
    Capability.APPROVE_DRAFT: {NOTARY: USER},
}

AGENTS = frozenset({OFFICE, CLIENT, MCP})
# Agents that always act for a logged-in user: check() refuses them without one. Outside MCP agents have none.
ACTS_FOR_A_USER = frozenset({OFFICE, CLIENT})


class PermissionDenied(Exception):
    def __init__(self, actor: Actor, capability: Capability, reason: str) -> None:
        super().__init__(f"{actor} may not {capability}: {reason}")
        self.actor, self.capability = actor, capability


def rule_for(actor: Actor, capability: Capability, on_behalf_of: Role | None = None) -> Rule:
    """The rule for this actor. An agent acting for a user never gets more than that user has."""
    rule = POLICY[capability].get(actor, NO)
    if actor in AGENTS and on_behalf_of is not None and POLICY[capability].get(Actor(on_behalf_of), NO) == NO:
        return NO
    return rule


def check(actor: Actor, capability: Capability, on_behalf_of: Role | None = None, *, approved: bool = False) -> None:
    """Raises PermissionDenied unless the actor may do this now. Agents pass approved=True only after the
    user's confirmation of this very call (ADK require_confirmation)."""
    if actor in ACTS_FOR_A_USER and on_behalf_of is None:
        raise PermissionDenied(actor, capability, "acts for no user")
    rule = rule_for(actor, capability, on_behalf_of)
    if rule == NO:
        raise PermissionDenied(actor, capability, "denied by the policy")
    if rule == USER and actor in AGENTS:
        raise PermissionDenied(actor, capability, "only a person can do this")
    if rule == APPROVAL and not approved:
        raise PermissionDenied(actor, capability, "needs the user's approval first")
