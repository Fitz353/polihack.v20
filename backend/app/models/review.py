"""What the agent and the notary produce from the documents: confirmed fields, checks, requests, legal
questions and drafts."""

from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamps, enum_column
from app.models.enums import (
    Actor,
    CheckKey,
    CheckStatus,
    DocType,
    DraftStatus,
    FieldStatus,
    LegalQuestionKind,
    LegalQuestionStatus,
    RequestKind,
    RequestStatus,
)

# Which extracted values a case field was confirmed from: a new document version finds the fields to mark
# out of date through this table.
case_field_source = Table(
    "case_field_source",
    Base.metadata,
    Column("case_field_id", ForeignKey("case_field.id", ondelete="CASCADE"), primary_key=True),
    Column("extracted_field_id", ForeignKey("extracted_field.id", ondelete="CASCADE"), primary_key=True),
)

# Which document versions a check result read (product.md 3: dependencies are a lookup, not a framework).
check_result_document = Table(
    "check_result_document",
    Base.metadata,
    Column("check_result_id", ForeignKey("check_result.id", ondelete="CASCADE"), primary_key=True),
    Column("document_id", ForeignKey("document.id", ondelete="CASCADE"), primary_key=True),
)


class CaseField(Timestamps, Base):
    """A value the contract is built from. Only the notary confirms it (product.md 2)."""

    __tablename__ = "case_field"
    __table_args__ = (UniqueConstraint("case_id", "field_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    field_key: Mapped[str] = mapped_column(String(64))
    value: Mapped[str] = mapped_column(Text)
    status: Mapped[FieldStatus] = mapped_column(enum_column(FieldStatus), default=FieldStatus.UNCONFIRMED)
    confirmed_by_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CheckResult(Timestamps, Base):
    """The latest result of one check on one case. A pass never certifies a document or the sale."""

    __tablename__ = "check_result"
    __table_args__ = (UniqueConstraint("case_id", "check_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    check_key: Mapped[CheckKey] = mapped_column(enum_column(CheckKey))
    status: Mapped[CheckStatus] = mapped_column(enum_column(CheckStatus))
    # The dependency lookup is check_result_document: the document versions this result read. A new version
    # of one of them marks only this result out of date, not every check on the same document type.
    # What the check compared: values, documents, pages. Shown in the Findings tab.
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class DocRequest(Timestamps, Base):
    """A request for a document or a clarification, shown by the client's assistant."""

    __tablename__ = "doc_request"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    to_user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    created_by_actor: Mapped[Actor] = mapped_column(enum_column(Actor))
    kind: Mapped[RequestKind] = mapped_column(enum_column(RequestKind))
    doc_type: Mapped[DocType | None] = mapped_column(enum_column(DocType))
    message: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[RequestStatus] = mapped_column(enum_column(RequestStatus), default=RequestStatus.OPEN)
    answer_text: Mapped[str | None] = mapped_column(Text)
    answer_document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LegalQuestion(Timestamps, Base):
    """Flagged by a check, decided only by the notary."""

    __tablename__ = "legal_question"
    # One question per kind: re-running a check updates it instead of asking again.
    __table_args__ = (UniqueConstraint("case_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    kind: Mapped[LegalQuestionKind] = mapped_column(enum_column(LegalQuestionKind))
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[LegalQuestionStatus] = mapped_column(
        enum_column(LegalQuestionStatus), default=LegalQuestionStatus.OPEN
    )
    decision: Mapped[str | None] = mapped_column(Text)
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Draft(Timestamps, Base):
    """A generated Word contract. Approval locks the data it was built from."""

    __tablename__ = "draft"
    __table_args__ = (UniqueConstraint("case_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[DraftStatus] = mapped_column(enum_column(DraftStatus), default=DraftStatus.GENERATED)
    storage_path: Mapped[str] = mapped_column(String(512))
    comment: Mapped[str | None] = mapped_column(Text)
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
