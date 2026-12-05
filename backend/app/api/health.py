from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import SessionDep

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok", "error"]
    database: str


@router.get("/health")
async def health(session: SessionDep, response: Response) -> Health:
    """Reports whether the app can reach the database. 503 with the error type when it can't."""
    try:
        await session.execute(text("SELECT 1"))
    except (OSError, SQLAlchemyError) as exc:
        response.status_code = 503
        return Health(status="error", database=f"unreachable: {type(exc).__name__}")
    return Health(status="ok", database="ok")
