"""Demo login, GET /me and the role switcher (product.md 7)."""

import json
from base64 import b64encode

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppUser
from app.models.enums import Role
from app.seed import USERS, seed
from app.services import auth


@pytest.fixture(autouse=True)
async def seeded(db: AsyncSession) -> None:
    await seed(db)


async def login(api: AsyncClient, username: str) -> dict[str, object]:
    response = await api.post("/api/auth/login", json={"username": username})
    assert response.status_code == 200, response.text
    return response.json()


async def user(db: AsyncSession, username: str) -> AppUser:
    found = await auth.find_user(db, username)
    assert found is not None
    return found


async def test_a_seeded_user_logs_in_and_me_returns_them(api: AsyncClient) -> None:
    logged_in = await login(api, "notary")
    me = await api.get("/api/me")

    assert logged_in["role"] == "notary"
    assert me.status_code == 200
    assert me.json() == logged_in


async def test_an_unknown_username_is_refused_and_ends_the_session(api: AsyncClient) -> None:
    await login(api, "notary")

    response = await api.post("/api/auth/login", json={"username": "nobody"})

    assert response.status_code == 401
    assert (await api.get("/api/me")).status_code == 401


async def test_me_without_a_login_is_401(api: AsyncClient) -> None:
    response = await api.get("/api/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not logged in"


async def test_the_role_switcher_logs_in_as_another_user(api: AsyncClient) -> None:
    await login(api, "notary")

    await login(api, "seller")
    me = (await api.get("/api/me")).json()

    assert (me["username"], me["role"]) == ("seller", "seller")


async def test_logout_ends_the_session(api: AsyncClient) -> None:
    await login(api, "buyer")

    response = await api.post("/api/auth/logout")

    assert response.status_code == 204
    assert (await api.get("/api/me")).status_code == 401


async def test_a_cookie_edited_to_another_user_is_refused(api: AsyncClient, db: AsyncSession) -> None:
    notary = await user(db, "notary")
    await login(api, "buyer")
    # payload.timestamp.signature: claim to be the notary, keeping the buyer's signature.
    _, timestamp, signature = api.cookies["notarly_session"].split(".")
    payload = b64encode(json.dumps({"user_id": notary.id}).encode()).decode()
    api.cookies.clear()

    me = await api.get("/api/me", headers={"Cookie": f"notarly_session={payload}.{timestamp}.{signature}"})

    assert me.status_code == 401


async def test_a_cookie_for_a_deleted_user_is_refused(api: AsyncClient, db: AsyncSession) -> None:
    # Its own user: the seeded ones are parties to the demo case, which keeps them from being deleted.
    db.add(AppUser(username="leaving", display_name="Leaving User", role=Role.BUYER))
    await db.flush()
    await login(api, "leaving")
    await db.delete(await user(db, "leaving"))
    await db.flush()

    assert (await api.get("/api/me")).status_code == 401


async def test_the_switcher_lists_the_seeded_users(api: AsyncClient) -> None:
    response = await api.get("/api/auth/users")

    assert response.status_code == 200
    listed = {(listed_user["username"], listed_user["role"]) for listed_user in response.json()}
    assert {(seeded_user["username"], str(seeded_user["role"])) for seeded_user in USERS} <= listed
