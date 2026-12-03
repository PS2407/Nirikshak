"""Admin commands.

python -m app.cli create-owner --email you@cdac.in --name "Your Name"
python -m app.cli seed-catalogue
"""

import argparse
import asyncio
import getpass
import sys

from app.core.security import PasswordPolicyError
from app.db.session import SessionLocal
from app.services.bootstrap import create_owner, seed_catalogue


async def _create_owner(email: str, name: str) -> None:
    password = getpass.getpass("Password for the owner account: ")
    if password != getpass.getpass("Repeat the password: "):
        sys.exit("Passwords do not match")
    async with SessionLocal() as db:
        try:
            await create_owner(db, email, password, name)
        except (PasswordPolicyError, ValueError) as exc:
            sys.exit(str(exc))
    print(f"Owner account created: {email}")


async def _seed() -> None:
    async with SessionLocal() as db:
        added = await seed_catalogue(db)
    print("Added: " + ", ".join(added) if added else "Nothing to add; the catalogue is already seeded.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    owner = sub.add_parser("create-owner", help="Create a platform owner account")
    owner.add_argument("--email", required=True)
    owner.add_argument("--name", required=True)
    sub.add_parser("seed-catalogue", help="Add CDAC Mumbai and the four PGCP courses")
    args = parser.parse_args()

    if args.command == "create-owner":
        asyncio.run(_create_owner(args.email, args.name))
    elif args.command == "seed-catalogue":
        asyncio.run(_seed())


if __name__ == "__main__":
    main()
