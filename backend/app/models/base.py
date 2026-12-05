"""The declarative base, shared column helpers, and the rule for which tables Alembic manages."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, MetaData, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Stable constraint names, so migrations can drop and rename them.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def enum_column(enum: type[StrEnum]) -> Enum:
    """A VARCHAR with a CHECK on the enum's values: adding a value later is a one-line migration."""
    return Enum(
        enum,
        name=enum.__name__.lower(),
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


# Tables other libraries create in our database: ADK's session store and agent 2's A2A task store.
FOREIGN_TABLES = frozenset({"sessions", "events", "app_states", "user_states", "adk_internal_metadata", "a2a_task"})


def is_ours(name: str | None, type_: str, _parent_names: object) -> bool:
    """Alembic's include_name hook: autogenerate never drops or alters FOREIGN_TABLES.

    A fixed list, not "tables in our metadata": a renamed or deleted model must still show up as a drop.
    """
    return not (type_ == "table" and name in FOREIGN_TABLES)
