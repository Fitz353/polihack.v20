"""Demo login: username only, seeded users (product.md 7). Identity comes from here, never from an agent.

Logging in or listing the demo users is not a capability in the policy: anyone may try, and what a user may do
afterwards is checked by the service they call.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppUser


async def find_user(db: AsyncSession, username: str) -> AppUser | None:
    return await db.scalar(select(AppUser).where(AppUser.username == username.strip()))


async def get_user(db: AsyncSession, user_id: int) -> AppUser | None:
    return await db.get(AppUser, user_id)


async def demo_users(db: AsyncSession) -> list[AppUser]:
    """Every user, for the demo role switcher ("View as: Notary / Seller / Buyer")."""
    return list(await db.scalars(select(AppUser).order_by(AppUser.id)))
