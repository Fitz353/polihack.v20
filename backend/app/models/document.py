"""The checklist (data, not code), uploaded documents and the fields read from them."""

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Timestamps, enum_column
from app.models.enums import Condition, ContractType, DocParty, DocType, Phase, ValidityKind


class DocumentRequirement(Base):
    """One checklist row: a new case type adds rows, not code (product.md 4)."""

    __tablename__ = "document_requirement"
    __table_args__ = (UniqueConstraint("contract_type", "doc_type", "from_party", "condition"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    contract_type: Mapped[ContractType] = mapped_column(enum_column(ContractType))
    doc_type: Mapped[DocType] = mapped_column(enum_column(DocType))
    from_party: Mapped[DocParty] = mapped_column(enum_column(DocParty))
    condition: Mapped[Condition] = mapped_column(enum_column(Condition))
    validity_kind: Mapped[ValidityKind] = mapped_column(enum_column(ValidityKind))
    validity_amount: Mapped[int | None] = mapped_column(Integer)
    phase: Mapped[Phase] = mapped_column(enum_column(Phase))


class Document(Timestamps, Base):
    """One version of an uploaded document. A new version sets is_current on it and clears it on the old one."""

    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("case_id", "doc_type", "party", "version"),
        Index(
            "uq_document_current",
            "case_id",
            "doc_type",
            "party",
            unique=True,
            postgresql_where="is_current",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("case_file.id", ondelete="CASCADE"))
    doc_type: Mapped[DocType] = mapped_column(enum_column(DocType))
    party: Mapped[DocParty] = mapped_column(enum_column(DocParty))
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_current: Mapped[bool] = mapped_column(default=True)
    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)

    fields: Mapped[list[ExtractedField]] = relationship(lazy="raise", cascade="all, delete-orphan")


class ExtractedField(Timestamps, Base):
    """A value the model read from a document, with where it came from so the notary can check it."""

    __tablename__ = "extracted_field"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    # Namespaced by party: seller.full_name, property.area_m2, property.cadastral_number, ...
    field_key: Mapped[str] = mapped_column(String(64))
    value: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    quote: Mapped[str | None] = mapped_column(Text)
