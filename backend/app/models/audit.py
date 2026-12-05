"""The audit trail: every agent action (TEAM_PLAN 3.3 rule 4)."""

from typing import Any

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, enum_column
from app.models.enums import Actor, Approval


class AgentAction(Timestamps, Base):
    __tablename__ = "agent_action"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[Actor] = mapped_column(enum_column(Actor))
    # The user the agent acts for; its rights never exceed theirs. Null for the client assistant's service identity.
    on_behalf_of_user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    case_id: Mapped[int | None] = mapped_column(ForeignKey("case_file.id", ondelete="SET NULL"))
    # The AG-UI thread (= ADK session) the action ran in, if any.
    thread_id: Mapped[str | None] = mapped_column(String(128))
    tool: Mapped[str] = mapped_column(String(64))
    args: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    approval: Mapped[Approval] = mapped_column(enum_column(Approval))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Set when the tool failed: the same error the model and the UI saw (rule 6).
    error: Mapped[str | None] = mapped_column(Text)
