"""Add two demo users to the selected database without duplicating them."""
import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import make_engine


def seed_users(session: Session) -> None:
    for name, role in (("demo_requester", "requester"), ("demo_agent", "agent")):
        existing = session.scalar(select(User).where(User.name == name))
        if existing is None:
            session.add(User(name=name, role=role))
        elif existing.role != role:
            raise ValueError(f"Demo user {name} has an unexpected role")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-support", action="store_true", help="Explicitly allow seeding the support database")
    args = parser.parse_args()
    engine = make_engine()
    if engine.url.database == "support" and not args.allow_support:
        parser.error("Set DATABASE_URL to a test database, or pass --allow-support for the local support database")
    with Session(engine) as session, session.begin():
        seed_users(session)
    engine.dispose()


if __name__ == "__main__":
    main()
