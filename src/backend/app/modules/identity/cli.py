"""User management: python -m app.modules.identity.cli {create-user,set-password} EMAIL."""

import argparse
import asyncio
import getpass
import sys

from app.modules.identity.domain import Role
from app.modules.identity.features.create_user import UserError, create_user, set_password
from app.shared.config import get_settings
from app.shared.db import create_engine, create_session_factory


def read_password() -> str:
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\n")
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise UserError("Passwords do not match")
    return password


async def run(args: argparse.Namespace) -> None:
    engine = create_engine(get_settings().database_url)
    try:
        async with create_session_factory(engine)() as session:
            password = read_password()
            if args.command == "create-user":
                user = await create_user(session, args.email, password, Role(args.role))
                print(f"Created {user.role} {user.email} ({user.id})")
            else:
                user = await set_password(session, args.email, password)
                print(f"Password changed for {user.email}")
            await session.commit()
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.modules.identity.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user", help="add a user (password from prompt or stdin)")
    create.add_argument("email")
    create.add_argument("--role", choices=[role.value for role in Role], default=Role.REVIEWER)
    reset = commands.add_parser("set-password", help="change a user's password")
    reset.add_argument("email")
    args = parser.parse_args(argv)
    try:
        asyncio.run(run(args))
    except UserError as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
