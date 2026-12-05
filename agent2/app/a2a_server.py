"""Agent 2 as an A2A server whose state lives in Postgres (TEAM_PLAN 3.3 rule 5).

A2A tasks go to the a2a_task table and ADK sessions to ADK's tables, both in the shared database, so a restart
of agent 2 loses nothing. The backend's Alembic skips these tables (FOREIGN_TABLES in backend/app/models/base.py).
"""

import os

from a2a.server.tasks import DatabaseTaskStore
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.applications import Starlette

from app.config import settings

TASK_TABLE = "a2a_task"
MODEL = "gemini-3.8-flash"


def client_assistant() -> LlmAgent:
    """The client's assistant. Its tools and instructions come in Phase 2 (roadmap); this is the A2A shell."""
    if settings.google_api_key is not None:
        # ADK's Gemini client reads the key from the environment.
        os.environ.setdefault("GOOGLE_API_KEY", settings.google_api_key.get_secret_value())
    return LlmAgent(
        name="client_assistant",
        model=MODEL,
        description="The client's assistant. Answers questions and requests meant for the client.",
        instruction="You are a notary client's assistant. Answer briefly; say you will ask your client when unsure.",
    )


def task_store(engine: AsyncEngine) -> DatabaseTaskStore:
    """One per process: a second store on the same table name fails (it declares the table again)."""
    return DatabaseTaskStore(engine, table_name=TASK_TABLE)


def build_a2a_app(engine: AsyncEngine, store: DatabaseTaskStore) -> Starlette:
    agent = client_assistant()
    runner = Runner(app_name=agent.name, agent=agent, session_service=DatabaseSessionService(db_engine=engine))
    return to_a2a(agent, port=8001, task_store=store, runner=runner)
