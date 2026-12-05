"""Users, cases, who is party to them, and booking requests."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, enum_column
from app.models.enums import BookingStatus, CaseStatus, ContractType, PartyRole, PropertyType, Role


class AppUser(Timestamps, Base):
    """A human who logs in. Demo login is username only (product.md 7)."""

    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[Role] = mapped_column(enum_column(Role))


class CaseFile(Timestamps, Base):
    """One notary case. `case` is an SQL keyword, hence case_file."""

    __tablename__ = "case_file"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(32), unique=True)
    contract_type: Mapped[ContractType] = mapped_column(enum_column(ContractType))
    property_type: Mapped[PropertyType] = mapped_column(enum_column(PropertyType))
    status: Mapped[CaseStatus] = mapped_column(enum_column(CaseStatus), default=CaseStatus.OPEN)
    appointment_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notary_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    # Answers that switch checklist rows and contract sections on, per party, because the seller and the buyer
    # answer separately: {"seller": {"married": true, "divorced": false}, "buyer": {...},
    #  "property": {"acquired_during_marriage": true, "mortgage": false}}.
    # A checklist row's Condition is read from its from_party's facts (a *_spouse row from its principal's),
    # APARTMENT from property_type, ACQUIRED_DURING_MARRIAGE and MORTGAGE from "property".
    facts: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    parties: Mapped[list[CaseParty]] = relationship(lazy="raise", cascade="all, delete-orphan")


class CaseParty(Base):
    __tablename__ = "case_party"
    __table_args__ = (UniqueConstraint("case_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    party_role: Mapped[PartyRole] = mapped_column(enum_column(PartyRole))


class BookingRequest(Timestamps, Base):
    """A client asks for a slot through their assistant; the notary accepts, which creates the case."""

    __tablename__ = "booking_request"

    id: Mapped[int] = mapped_column(primary_key=True)
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    party_role: Mapped[PartyRole] = mapped_column(enum_column(PartyRole))
    contract_type: Mapped[ContractType] = mapped_column(enum_column(ContractType))
    property_type: Mapped[PropertyType] = mapped_column(enum_column(PropertyType))
    slot_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The assistant's questions and the client's answers (married, mortgage, ...): become the case facts.
    answers: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[BookingStatus] = mapped_column(enum_column(BookingStatus), default=BookingStatus.PENDING)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("case_file.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
