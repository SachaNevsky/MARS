"""Admin script to create a clinician or administrator account.

Usage (from MARS root):
    uv run --env-file .env python packages/api/scripts/create_user.py
"""

import asyncio
import sys
from getpass import getpass

from sqlalchemy import select

from app.database import AsyncSessionLocal
from shared.models import User
from shared.security import hash_password


ALLOWED_ROLES = {"clinician", "administrator"}


async def create_user() -> None:
    print("Create a new MARS user.\n")

    name = input("Full name: ").strip()
    if not name:
        sys.exit("Name cannot be empty.")

    email = input("Email: ").strip().lower()
    if "@" not in email:
        sys.exit("Email looks invalid.")

    role = input(f"Role ({'/'.join(sorted(ALLOWED_ROLES))}): ").strip().lower()
    if role not in ALLOWED_ROLES:
        sys.exit(f"Role must be one of: {', '.join(sorted(ALLOWED_ROLES))}")

    password = getpass("Password: ")
    if len(password) < 8:
        sys.exit("Password must be at least 8 characters.")
    confirm = getpass("Confirm password: ")
    if password != confirm:
        sys.exit("Passwords do not match.")

    async with AsyncSessionLocal() as db:
        # Refuse to create a duplicate email rather than letting the DB
        # raise a less friendly IntegrityError.
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is not None:
            sys.exit(f"A user with email {email} already exists.")

        user = User(
            name=name,
            email=email,
            hashed_password=hash_password(password),
            role=role,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        print(f"\nCreated user {user.email} (role={user.role}, id={user.id})")


if __name__ == "__main__":
    asyncio.run(create_user())
