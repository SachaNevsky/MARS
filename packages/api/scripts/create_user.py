"""Admin script to create a clinician or administrator account.

Interactive (prompts for everything):
    uv run --env-file .env python packages/api/scripts/create_user.py

Non-interactive (for automation, e.g. setup.sh):
    uv run --env-file .env python packages/api/scripts/create_user.py \
        --name "Test User" --email test@test.com --password testtest \
        --role clinician --if-not-exists
"""

import argparse
import asyncio
import sys
from getpass import getpass

from sqlalchemy import select

from shared.database import AsyncSessionLocal
from shared.models import User
from shared.security import hash_password

ALLOWED_ROLES = {"clinician", "administrator"}


async def create_user(
    name: str | None = None,
    email: str | None = None,
    password: str | None = None,
    role: str | None = None,
    if_not_exists: bool = False,
) -> None:
    # Interactive prompts for any field not supplied via flags.
    if name is None:
        name = input("Full name: ").strip()
    if not name:
        sys.exit("Name cannot be empty.")

    if email is None:
        email = input("Email: ").strip().lower()
    else:
        email = email.strip().lower()
    if "@" not in email:
        sys.exit("Email looks invalid.")

    if role is None:
        role = input(f"Role ({'/'.join(sorted(ALLOWED_ROLES))}): ").strip().lower()
    else:
        role = role.strip().lower()
    if role not in ALLOWED_ROLES:
        sys.exit(f"Role must be one of: {', '.join(sorted(ALLOWED_ROLES))}")

    if password is None:
        password = getpass("Password: ")
        if len(password) < 8:
            sys.exit("Password must be at least 8 characters.")
        confirm = getpass("Confirm password: ")
        if password != confirm:
            sys.exit("Passwords do not match.")
    elif len(password) < 8:
        sys.exit("Password must be at least 8 characters.")

    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is not None:
            if if_not_exists:
                print(f"User {email} already exists - skipping.")
                return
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


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Create a MARS user.")
    p.add_argument("--name")
    p.add_argument("--email")
    p.add_argument("--password")
    p.add_argument("--role", choices=sorted(ALLOWED_ROLES))
    p.add_argument(
        "--if-not-exists",
        action="store_true",
        help="Exit quietly (success) if the email already exists.",
    )
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    asyncio.run(
        create_user(
            name=args.name,
            email=args.email,
            password=args.password,
            role=args.role,
            if_not_exists=args.if_not_exists,
        )
    )
