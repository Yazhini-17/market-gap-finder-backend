"""Standalone admin-account seeder.

Run this directly against your production database whenever you need to
create or rotate the admin login, without waiting for a redeploy:

    cd backend
    DATABASE_URL="mysql+pymysql://user:pass@host:port/dbname" \\
    ADMIN_EMAIL="you@example.com" \\
    ADMIN_PASSWORD="a-strong-password" \\
    python -m scripts.seed_admin

If ADMIN_EMAIL / ADMIN_PASSWORD aren't set, it falls back to whatever is
already configured in app/auth.py (env vars there, or the demo default).

This is idempotent: safe to run as many times as you like. It will
create the admin account if missing, or update its password and
is_admin flag if it already exists.
"""
from __future__ import annotations

import sys

from app.auth import ADMIN_EMAIL, ADMIN_PASSWORD, seed_admin_user
from app.db import SessionLocal, init_db


def main() -> None:
    print(f"Seeding admin account: {ADMIN_EMAIL}")
    if ADMIN_PASSWORD == "MarketGap@Admin1":
        print(
            "WARNING: ADMIN_PASSWORD is not set — using the default demo "
            "password. Set ADMIN_EMAIL and ADMIN_PASSWORD env vars before "
            "running this against production.",
            file=sys.stderr,
        )

    init_db()
    db = SessionLocal()
    try:
        seed_admin_user(db)
        print("Done. Admin account is ready to sign in with the configured credentials.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
