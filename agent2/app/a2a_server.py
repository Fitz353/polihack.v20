"""Agent 2 as an A2A server whose state lives in Postgres (TEAM_PLAN 3.3 rule 5).

A2A tasks go to the a2a_task table and ADK sessions to ADK's tables, both in the shared database, so a restart
of agent 2 loses nothing. The backend's Alembic skips these tables (FOREIGN_TABLES in backend/app/models/base.py).

Only the backend calls it (app/auth.py), for one client at a time: that client is the ADK session's user.
"""

import os

from a2a.server.tasks import DatabaseTaskStore
from google.adk.a2a.converters.part_converter import A2A_DATA_PART_END_TAG, A2A_DATA_PART_START_TAG
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import Runner
from google.adk.sessions import DatabaseSessionService
from google.genai import types
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.applications import Starlette

from app.a2a_messages import ClarificationRequest, DocumentRequest, a2a_message
from app.config import settings
from app.tools import TOOLS

TASK_TABLE = "a2a_task"
# Two tries, then the model's real error ends the turn: the default retries an overloaded model (503) with growing
# waits, which looks like a turn that hangs for minutes.
RETRIES = types.HttpRetryOptions(initial_delay=1, attempts=2)
# A model call that never answers ends the turn with a timeout error after a minute, not a turn that spins forever.
CALL_LIMIT = types.GenerateContentConfig(http_options=types.HttpOptions(timeout=60_000))

INSTRUCTION = """You are Paperclip, the assistant of one client (a seller or a buyer) of a Romanian notary's office. You
help your client get their apartment-sale case ready: explain what is needed and why, list their open requests
(my_requests) and their checklist (my_checklist). To show your client the documents they must upload, use
show_my_requests: they upload from the cards it shows. To book an appointment, use show_free_slots: your client
picks a time and books it from the card. Messages from the office's agent about a new request are
already in this conversation: tell your client about them. Answer a request with answer_request only with your
client's words; your client confirms every answer before it is sent. Never claim a tool did something it didn't
return; if a tool returns an error, say so plainly. Be short and friendly, in plain text (no Markdown: the chat
shows it as typed)."""


def _office_message(content: types.Content | None) -> bytes | None:
    """The A2A DataPart the office sent, as ADK hands it over: JSON inside tags, in an inline text blob."""
    for part in (content.parts or []) if content else []:
        data = part.inline_data.data if part.inline_data else None
        if data and data.startswith(A2A_DATA_PART_START_TAG) and data.endswith(A2A_DATA_PART_END_TAG):
            return data[len(A2A_DATA_PART_START_TAG) : -len(A2A_DATA_PART_END_TAG)]
    return None


def _reply(text: str) -> types.Content:
    return types.Content(role="model", parts=[types.Part(text=text)])


async def receive_office_message(callback_context: CallbackContext) -> types.Content | None:
    """A message from the office agent is acknowledged by code, without a model call: it stays in this client's
    conversation, and the client hears about it when they next talk to their assistant (who can also fetch it
    with my_requests). Text from anyone else goes to the model as usual."""
    raw = _office_message(callback_context.user_content)
    if raw is None:
        return None
    try:
        message = a2a_message.validate_json(raw)
    except ValidationError as error:
        return _reply(f"Not a message I understand: {error.error_count()} invalid fields")
    match message:
        case DocumentRequest():
            return _reply(f"Noted request {message.request_id} (document: {message.doc_type}). I will tell my client.")
        case ClarificationRequest():
            return _reply(f"Noted request {message.request_id} (a question). I will ask my client.")
        case _:
            return _reply(f"Not handled yet: {message.type}")


def default_model() -> BaseLlm | str:
    if settings.google_api_key is not None:
        # ADK's Gemini client reads the key from the environment.
        os.environ.setdefault("GOOGLE_API_KEY", settings.google_api_key.get_secret_value())
    return Gemini(model=settings.gemini_model, retry_options=RETRIES)


def client_assistant(model: BaseLlm | str | None = None) -> LlmAgent:
    return LlmAgent(
        name="client_assistant",
        model=model if model is not None else default_model(),
        description="A notary client's assistant. Receives the office's requests for its client.",
        instruction=INSTRUCTION,
        tools=list(TOOLS),
        before_agent_callback=receive_office_message,
        generate_content_config=CALL_LIMIT,
    )


def task_store(engine: AsyncEngine) -> DatabaseTaskStore:
    """One per process: a second store on the same table name fails (it declares the table again)."""
    return DatabaseTaskStore(engine, table_name=TASK_TABLE)


def build_a2a_app(engine: AsyncEngine, store: DatabaseTaskStore) -> Starlette:
    agent = client_assistant()
    runner = Runner(app_name=agent.name, agent=agent, session_service=DatabaseSessionService(db_engine=engine))
    return to_a2a(agent, port=8001, task_store=store, runner=runner)
