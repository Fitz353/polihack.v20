"""Agent 2, the client assistant: its own service on port 8001, reached over A2A (docs/product.md section 2)."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine
from starlette.middleware.authentication import AuthenticationMiddleware

from app.a2a_server import build_a2a_app, task_store
from app.auth import ServiceTokenBackend, unauthorized
from app.config import settings

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
store = task_store(engine)
a2a_app = build_a2a_app(engine, store)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    # A mounted app's lifespan doesn't run on its own, and to_a2a adds its routes (agent card, JSON-RPC) there.
    async with a2a_app.router.lifespan_context(a2a_app):
        yield
    await engine.dispose()


app = FastAPI(title="NOTARLY client assistant", lifespan=lifespan)
# Only the backend, with the service token and the client it acts for, gets past the agent card (app/auth.py).
app.add_middleware(AuthenticationMiddleware, backend=ServiceTokenBackend(), on_error=unauthorized)


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/health")
async def health() -> Health:
    return Health(status="ok")


# Last: the A2A routes (/.well-known/agent-card.json and the JSON-RPC endpoint at /) take everything else.
app.mount("/", a2a_app)
