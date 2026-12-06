import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.api import assistant, auth, capabilities, case_work, cases, health, my_assistant
from app.api.agent import mount_agent
from app.config import settings
from app.db import engine
from app.frontend import mount_frontend
from app.mcp import server as mcp_server
from app.policy import PermissionDenied
from app.services.checks import CaseNotFound


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    if "session_secret" not in settings.model_fields_set:
        logging.getLogger("uvicorn.error").warning(
            "SESSION_SECRET is not set: a random key is used, so every restart logs everyone out (see .env.example)"
        )
    async with mcp_server.http_app.lifespan(_app):  # the MCP endpoint's session manager
        yield
    await engine.dispose()


app = FastAPI(title="NOTARLY", lifespan=lifespan)
# The login session: a signed, httponly cookie holding only the user's id (app/api/deps.py reads it), valid for
# Starlette's default 14 days from login.
app.add_middleware(
    SessionMiddleware, secret_key=settings.session_secret, session_cookie="notarly_session", same_site="lax"
)


@app.exception_handler(PermissionDenied)
async def permission_denied(_request: Request, error: PermissionDenied) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=403)


@app.exception_handler(CaseNotFound)
async def case_not_found(_request: Request, _error: CaseNotFound) -> JSONResponse:
    return JSONResponse({"detail": "No such case"}, status_code=404)


app.include_router(health.router, prefix="/api")
app.include_router(capabilities.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(cases.router, prefix="/api")
app.include_router(case_work.router, prefix="/api")
app.include_router(assistant.router, prefix="/api")
app.include_router(my_assistant.router, prefix="/api")
mount_agent(app)
app.mount("/api/mcp", mcp_server.http_app)  # MCP (app/mcp/server.py); clients post to /api/mcp/

# Last: the frontend's catch-all route must not shadow the API.
if settings.frontend_dist is not None:
    mount_frontend(app, settings.frontend_dist)
