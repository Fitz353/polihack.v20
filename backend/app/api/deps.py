"""Who is calling: the logged-in user from the session cookie (set by POST /api/auth/login), or agent 2, the client
assistant, with its service token and the client it acts for."""

import hmac
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import settings
from app.db import SessionDep
from app.models import AppUser
from app.models.enums import Role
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


def is_service_token(authorization: str | None) -> bool:
    """`Authorization: Bearer <AGENT2_SERVICE_TOKEN>`, compared in constant time. No token configured: never."""
    expected = settings.agent2_service_token
    scheme, _, given = (authorization or "").partition(" ")
    if expected is None or scheme.lower() != "bearer" or not given:
        return False
    return hmac.compare_digest(given.encode(), expected.get_secret_value().encode())


async def assistant_client(
    db: SessionDep,
    authorization: Annotated[str | None, Header()] = None,
    x_on_behalf_of: Annotated[int | None, Header()] = None,
) -> AppUser:
    """Agent 2 acting for one client: the service token proves it is agent 2, X-On-Behalf-Of names the client.
    The client must be a seller or a buyer; the services then scope everything to that client's cases and rights."""
    if not is_service_token(authorization):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not the client assistant", {"WWW-Authenticate": "Bearer"})
    user = await auth.get_user(db, x_on_behalf_of) if x_on_behalf_of is not None else None
    if user is None or user.role not in (Role.SELLER, Role.BUYER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The client assistant acts only for a seller or a buyer")
    return user


AssistantClient = Annotated[AppUser, Depends(assistant_client)]
