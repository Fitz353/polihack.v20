from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.config import settings
from app.db import engine
from app.frontend import mount_frontend


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    yield
    await engine.dispose()


app = FastAPI(title="NOTARLY", lifespan=lifespan)
app.include_router(health.router, prefix="/api")

# Last: the frontend's catch-all route must not shadow the API.
if settings.frontend_dist is not None:
    mount_frontend(app, settings.frontend_dist)
