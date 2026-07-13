"""MySQL persistence layer, via SQLAlchemy.

Connection is configured entirely through DATABASE_URL (see .env.example).
Default assumes a local MySQL Workbench instance with a `market_gap_finder`
schema already created (see database/schema.sql for the DDL, which
SQLAlchemy's create_all() also reproduces automatically on startup).
"""
from __future__ import annotations

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:root@localhost:3306/market_gap_finder",
)

# SQLite fallback for local dev/testing without a MySQL server running
# (e.g. `DATABASE_URL=sqlite:///./dev.db`). Production should always use MySQL.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _sync_missing_columns() -> None:
    """Lightweight auto-migration: add any columns that exist on the ORM
    models but not yet on the live table (e.g. after pulling code that
    added a new column to an existing model). This does NOT drop/alter
    existing columns or handle renames/removals — it only ever adds new
    ones, so it's safe to run on every startup. For anything beyond
    simple additive changes, use a real migration tool (e.g. Alembic).
    """
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue  # create_all() will have already made brand-new tables

            existing_columns = {col["name"] for col in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing_columns:
                    continue

                col_type = column.type.compile(dialect=engine.dialect)
                nullable_clause = "NULL" if column.nullable else "NOT NULL"

                default_clause = ""
                if column.default is not None and getattr(column.default, "is_scalar", False):
                    default_value = column.default.arg
                    if isinstance(default_value, bool):
                        default_clause = f" DEFAULT {1 if default_value else 0}"
                    elif isinstance(default_value, (int, float)):
                        default_clause = f" DEFAULT {default_value}"
                    elif isinstance(default_value, str):
                        escaped = default_value.replace("'", "''")
                        default_clause = f" DEFAULT '{escaped}'"

                ddl = (
                    f"ALTER TABLE {table.name} ADD COLUMN {column.name} "
                    f"{col_type} {nullable_clause}{default_clause}"
                )
                conn.execute(text(ddl))


def init_db() -> None:
    """Create tables if they don't exist yet (idempotent), then add any
    columns that are new on the models but missing from existing tables.
    """
    from app import db_models  # noqa: F401  (register models on Base.metadata)

    Base.metadata.create_all(bind=engine)
    _sync_missing_columns()
