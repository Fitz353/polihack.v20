import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppUser, CaseFile, CaseParty, Document, DocumentRequirement
from app.models.base import FOREIGN_TABLES, Base, is_ours
from app.models.enums import ContractType, DocParty, DocType, PartyRole, PropertyType, Role
from app.seed import APARTMENT_SALE, USERS, seed


async def test_migrations_match_the_models_and_ignore_other_tables(db: AsyncSession) -> None:
    connection = await db.connection()

    def diff(sync_connection: object) -> list[object]:
        context = MigrationContext.configure(sync_connection, opts={"include_name": is_ours})  # type: ignore[arg-type]
        return compare_metadata(context, Base.metadata)

    # Empty: the migrations create exactly our tables, and ADK's or A2A's tables in the same database are skipped.
    assert await connection.run_sync(diff) == []


def test_no_table_reuses_an_adk_or_a2a_name() -> None:
    assert not (FOREIGN_TABLES | {"tasks"}) & set(Base.metadata.tables)


async def test_seed_twice_adds_each_row_once(db: AsyncSession) -> None:
    await seed(db)
    await seed(db)

    usernames = [user["username"] for user in USERS]
    users = await db.scalar(select(func.count()).select_from(AppUser).where(AppUser.username.in_(usernames)))
    requirements = await db.scalar(select(func.count()).select_from(DocumentRequirement))
    assert users == len(USERS)
    assert requirements == len(APARTMENT_SALE)


async def _case(db: AsyncSession) -> tuple[CaseFile, AppUser]:
    await seed(db)
    notary = (await db.scalars(select(AppUser).where(AppUser.role == Role.NOTARY))).one()
    case = CaseFile(
        number="T-1",
        contract_type=ContractType.APARTMENT_SALE,
        property_type=PropertyType.APARTMENT,
        notary_id=notary.id,
    )
    db.add(case)
    await db.flush()
    return case, notary


async def test_related_rows_load_only_when_asked(db: AsyncSession) -> None:
    case, notary = await _case(db)
    db.add(CaseParty(case_id=case.id, user_id=notary.id, party_role=PartyRole.SELLER))
    await db.flush()
    db.expunge_all()

    loaded = (await db.scalars(select(CaseFile).where(CaseFile.id == case.id))).one()
    with pytest.raises(InvalidRequestError):
        _ = loaded.parties  # lazy="raise": async code never loads relationships by accident


async def test_only_one_current_version_per_document(db: AsyncSession) -> None:
    case, notary = await _case(db)

    def version(n: int) -> Document:
        return Document(
            case_id=case.id,
            doc_type=DocType.ID_CARD,
            party=DocParty.SELLER,
            version=n,
            uploaded_by_id=notary.id,
            filename=f"id-{n}.pdf",
            storage_path=f"uploads/id-{n}.pdf",
            mime_type="application/pdf",
            size_bytes=1,
        )

    db.add(version(1))
    await db.flush()
    db.add(version(2))
    with pytest.raises(IntegrityError):
        await db.flush()


async def test_the_database_rejects_unknown_enum_values(db: AsyncSession) -> None:
    # Raw SQL, past SQLAlchemy's own check: the CHECK constraint guards writes from anywhere.
    with pytest.raises(IntegrityError, match="ck_app_user_role"):
        await db.execute(text("INSERT INTO app_user (username, display_name, role) VALUES ('x', 'X', 'admin')"))
