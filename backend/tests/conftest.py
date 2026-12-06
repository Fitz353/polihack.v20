from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.a2a_messages import A2AMessage
from app.agent import assistant_link
from app.db import engine, get_session
from app.main import app
from app.models import AppUser, CaseFile, CaseParty, Document, ExtractedField
from app.models.enums import ContractType, DocParty, DocType, PartyRole, PropertyType
from app.seed import seed
from app.services import auth


@pytest.fixture(autouse=True)
def a2a_sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, A2AMessage]]:
    """Tests never reach agent 2: what the office agent sends it over A2A is recorded here, as (client id, message)."""
    sent: list[tuple[int, A2AMessage]] = []

    async def record(client_user_id: int, message: A2AMessage) -> str:
        sent.append((client_user_id, message))
        return "TASK_STATE_COMPLETED"

    monkeypatch.setattr(assistant_link, "send", record)
    return sent


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    """A session inside a transaction that is rolled back after the test, so tests never leave rows behind.

    Needs a migrated database (uv run alembic upgrade head), as in CI.
    """
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest.fixture
async def api(db: AsyncSession) -> AsyncIterator[AsyncClient]:
    """A client whose endpoints use the test's `db` session: they see the test's rows, and everything they write
    is rolled back with it. Keeps cookies between requests, like a browser. All requests share one session, so
    reads may come from cached objects and a missing commit() in an endpoint won't fail a test here."""

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield db

    app.dependency_overrides[get_session] = test_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_session, None)


# A demo-like case and its documents, shared by the checks and reading tests.


async def user(db: AsyncSession, username: str) -> AppUser:
    found = await auth.find_user(db, username)
    assert found is not None
    return found


async def add_doc(db: AsyncSession, case: CaseFile, doc_type: DocType, party: DocParty, version: int = 1, **values):
    uploader = await user(db, "notary")
    if version > 1:
        old = await db.scalar(
            select(Document).where(Document.case_id == case.id, Document.doc_type == doc_type, Document.is_current)
        )
        assert old is not None
        old.is_current = False
        await db.flush()
    doc = Document(
        case_id=case.id,
        doc_type=doc_type,
        party=party,
        version=version,
        uploaded_by_id=uploader.id,
        filename=f"{doc_type}.pdf",
        storage_path=f"test/{doc_type}-{version}.pdf",
        mime_type="application/pdf",
        size_bytes=1,
    )
    db.add(doc)
    await db.flush()
    db.add_all(
        ExtractedField(document_id=doc.id, field_key=key.replace("__", "."), value=v) for key, v in values.items()
    )
    await db.commit()  # committed like a real upload (the test's outer transaction still rolls it back)
    return doc


@pytest.fixture
async def case(db: AsyncSession) -> CaseFile:
    await seed(db)
    notary = await user(db, "notary")
    case = CaseFile(
        number="TEST-1",
        contract_type=ContractType.APARTMENT_SALE,
        property_type=PropertyType.APARTMENT,
        appointment_at=datetime(2026, 12, 7, 10, tzinfo=UTC),
        notary_id=notary.id,
        facts={"seller": {"married": False, "divorced": False}, "buyer": {"married": False, "divorced": False}},
    )
    db.add(case)
    await db.commit()
    return case


@pytest.fixture
async def parties(db: AsyncSession, case: CaseFile) -> dict[str, int]:
    """The seeded seller and buyer as the case's parties: {"seller": user id, "buyer": user id}."""
    ids = {name: (await user(db, name)).id for name in ("seller", "buyer")}
    db.add_all(
        [
            CaseParty(case_id=case.id, user_id=ids["seller"], party_role=PartyRole.SELLER),
            CaseParty(case_id=case.id, user_id=ids["buyer"], party_role=PartyRole.BUYER),
        ]
    )
    await db.commit()
    return ids
