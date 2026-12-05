from uuid import uuid4

from a2a.server.context import ServerCallContext
from a2a.types import Task, TaskState, TaskStatus
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.a2a_server import TASK_TABLE
from app.config import settings
from app.main import app, store


async def test_tasks_are_kept_in_postgres() -> None:
    """A task the server saves is a row in a2a_task: a restart of agent 2 reads it back from there."""
    context = ServerCallContext()
    task = Task(id=uuid4().hex, context_id=uuid4().hex, status=TaskStatus(state=TaskState.TASK_STATE_WORKING))
    await store.save(task, context)

    other_connection = create_async_engine(settings.database_url)
    try:
        async with other_connection.connect() as connection:
            rows = await connection.scalar(text(f"SELECT count(*) FROM {TASK_TABLE} WHERE id = :id"), {"id": task.id})
        assert rows == 1
        loaded = await store.get(task.id, context)
        assert loaded is not None
        assert loaded.status.state == TaskState.TASK_STATE_WORKING
    finally:
        await store.delete(task.id, context)
        await other_connection.dispose()


async def test_serves_its_agent_card() -> None:
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/.well-known/agent-card.json")

    assert response.status_code == 200
    assert response.json()["name"] == "client_assistant"
