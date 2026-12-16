import os

from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine


def database_url() -> str | URL:
    """DATABASE_URL takes priority; the fallback targets only the support database."""
    if url := os.getenv("DATABASE_URL"):
        return url
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "support"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database="support",
    )


def make_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)
