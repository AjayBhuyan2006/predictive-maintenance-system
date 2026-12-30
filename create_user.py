"""
Create an API user. The password is typed at a hidden prompt, never passed on the command line.

    python create_user.py --email you@example.com --name "Your Name" --role admin
"""

import argparse
import getpass
import os
import sys

sys.path.insert(0, "src")

from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database.models import ROLES
from database.repositories import users
from database.security import MIN_PASSWORD_LENGTH, hash_password
from database.session import build_engine, build_session_factory, url_from_env


def main():
    parser = argparse.ArgumentParser(description="Create an API user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", help="required for a new user")
    parser.add_argument("--role", choices=ROLES, default="viewer")
    parser.add_argument("--reset-password", action="store_true", help="set a new password for an existing user")
    args = parser.parse_args()

    load_dotenv()
    url = url_from_env(os.environ)
    if not url:
        sys.exit("PM_DATABASE_URL is not set (see .env.example).")
    if not args.reset_password and not args.name:
        sys.exit("--name is required for a new user.")
    if "@" not in args.email or ":" in args.email:
        sys.exit("Enter a valid email address.")

    password = getpass.getpass(f"Password (at least {MIN_PASSWORD_LENGTH} characters): ")
    if len(password) < MIN_PASSWORD_LENGTH:
        sys.exit("The password is too short.")
    if password != getpass.getpass("Repeat the password: "):
        sys.exit("The passwords do not match.")

    try:
        with build_session_factory(build_engine(url))() as session:
            if args.reset_password:
                user = users.get_by_email(session, args.email)
                if user is None:
                    sys.exit("No user has this email.")
                user.password_hash = hash_password(password)
            else:
                users.add(session, args.name, args.email, password, args.role)
            session.commit()
    except IntegrityError:
        sys.exit("A user with this email already exists.")
    except SQLAlchemyError as error:
        sys.exit(f"Database error ({type(error).__name__}). Check PM_DATABASE_URL and run: alembic upgrade head")
    done = "Password changed for" if args.reset_password else f"Created {args.role} user"
    print(f"{done} {args.email.lower()}.")


if __name__ == "__main__":
    main()
