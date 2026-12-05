"""Demo login, logout, the role switcher's user list and GET /me (docs/product.md 7). Owner: Seceac."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import NOT_LOGGED_IN, SESSION_USER_ID, CurrentUser
from app.db import SessionDep
from app.schemas.case import Login, User
from app.services import auth

router = APIRouter(tags=["auth"])


@router.post("/auth/login", responses={401: {"description": "No user with this username"}})
async def login(body: Login, request: Request, db: SessionDep) -> User:
    """Demo login: username only, sets the session cookie. The role switcher logs in as another seeded user.
    Every attempt ends the current session first: after a 401 nobody is logged in."""
    request.session.clear()
    user = await auth.find_user(db, body.username)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown username")
    request.session[SESSION_USER_ID] = user.id
    return User.model_validate(user)


@router.post("/auth/logout", status_code=204)
async def logout(request: Request) -> None:
    request.session.clear()


@router.get("/auth/users")
async def demo_users(db: SessionDep) -> list[User]:
    """The seeded users the demo role switcher ("View as") offers; it logs in as the one picked."""
    return [User.model_validate(user) for user in await auth.demo_users(db)]


@router.get("/me", responses=NOT_LOGGED_IN)
async def me(user: CurrentUser) -> User:
    return User.model_validate(user)
