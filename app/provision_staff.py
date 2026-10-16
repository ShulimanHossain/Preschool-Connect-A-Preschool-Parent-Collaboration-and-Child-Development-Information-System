"""Provision a staff account; staff roles cannot be self-registered."""
import argparse
from datetime import date
from getpass import getpass
import re

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Authority, Teacher, User
from app.security import hash_password
from app.settings import secret_key
from database import engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("teacher", "authority"), required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--phone")
    parser.add_argument("--hire-date", help="YYYY-MM-DD, teachers only")
    parser.add_argument("--designation", help="Required for authority accounts")
    args = parser.parse_args()
    try:
        secret_key()
    except RuntimeError as exc:
        parser.error(str(exc))
    email, name = args.email.strip().lower(), args.name.strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        parser.error("--email must be a valid address")
    if not name:
        parser.error("--name cannot be blank")
    if args.role == "authority" and not (args.designation or "").strip():
        parser.error("--designation is required for authority accounts")
    try:
        hire_date = date.fromisoformat(args.hire_date) if args.hire_date else None
    except ValueError:
        parser.error("--hire-date must use YYYY-MM-DD")
    password = getpass("Password (12+ characters): ")
    if len(password) < 12 or password != getpass("Confirm password: "):
        parser.error("Passwords must match and contain at least 12 characters")
    user = User(email=email, password_hash=hash_password(password))
    if args.role == "teacher":
        profile = Teacher(full_name=name, phone=args.phone, hire_date=hire_date, user=user)
    else:
        profile = Authority(full_name=name, phone=args.phone, designation=args.designation.strip(), user=user)
    with Session(engine) as db:
        db.add(profile)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            parser.error("Account email already exists or violates a database constraint")
    print(f"Created {args.role} account for {email}")


if __name__ == "__main__":
    main()
