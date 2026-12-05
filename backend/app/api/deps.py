"""Who is calling: the logged-in user from the session cookie (set by POST /api/auth/login)."""

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status

from app.db import SessionDep
from app.models import AppUser
from app.services import auth

# The only thing the session cookie holds.
SESSION_USER_ID = "user_id"

NOT_LOGGED_IN: dict[int | str, dict[str, Any]] = {401: {"description": "Not logged in"}}


async def current_user(request: Request, db: SessionDep) -> AppUser:
    """The logged-in user, or 401. A cookie for a user that no longer exists counts as not logged in."""
    user_id = request.session.get(SESSION_USER_ID)
    user = await auth.get_user(db, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    return user


CurrentUser = Annotated[AppUser, Depends(current_user)]
