import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.api import auth, capabilities, case_work, cases, health
from app.config import settings
from app.db import engine
from app.frontend import mount_frontend


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    if "session_secret" not in settings.model_fields_set:
        logging.getLogger("uvicorn.error").warning(
            "SESSION_SECRET is not set: a random key is used, so every restart logs everyone out (see .env.example)"
        )
    yield
    await engine.dispose()


app = FastAPI(title="NOTARLY", lifespan=lifespan)
# The login session: a signed, httponly cookie holding only the user's id (app/api/deps.py reads it), valid for
# Starlette's default 14 days from login.
app.add_middleware(
    SessionMiddleware, secret_key=settings.session_secret, session_cookie="notarly_session", same_site="lax"
)
app.include_router(health.router, prefix="/api")
app.include_router(capabilities.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(cases.router, prefix="/api")
app.include_router(case_work.router, prefix="/api")

# Last: the frontend's catch-all route must not shadow the API.
if settings.frontend_dist is not None:
    mount_frontend(app, settings.frontend_dist)
