"""Agent 2, the client assistant: its own service on port 8001, reached over A2A (docs/product.md section 2)."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="NOTARLY client assistant")


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/health")
async def health() -> Health:
    return Health(status="ok")
