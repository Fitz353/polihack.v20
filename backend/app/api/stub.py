"""Endpoints that exist in the contract but are not built yet answer 501 with who builds them: a real error the
frontend shows (CLAUDE.md rule 6), never fake data. Delete the call when the endpoint is built."""

from typing import Any, NoReturn

from fastapi import HTTPException, status

NOT_BUILT: dict[int | str, dict[str, Any]] = {501: {"description": "Not built yet (Phase 0 contract stub)"}}


def not_built(owner: str) -> NoReturn:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, f"Not built yet: {owner} builds this in Phase 1-2")
