"""SQLAlchemy ORM models — the MySQL-backed replacement for the old
in-memory app/data.py lists.
"""
from __future__ import annotations

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    """Registered accounts for email/password auth. Passwords are never
    stored in plaintext — only a salted PBKDF2 hash (see app/auth.py)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(190), unique=True, index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    password_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Pincode(Base):
    """Reference table: one row per Tamil Nadu pincode we know about.

    `population` is sourced either from our curated Census-2011-derived
    seed dataset (see app/seed_data.py) or, for pincodes imported live via
    the /api/live/import endpoint, from India Post's PIN lookup combined
    with a user-supplied or district-average estimate — the Government of
    India does not publish population figures at PIN-code granularity, so
    any PIN-level number is necessarily an estimate. `population_source`
    records which case applies for a given row.
    """

    __tablename__ = "pincodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pincode: Mapped[str] = mapped_column(String(6), unique=True, index=True, nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(80), default="Tamil Nadu")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    population: Mapped[int] = mapped_column(Integer, nullable=False)
    population_source: Mapped[str] = mapped_column(String(200), default="Census 2011 (locality-level estimate)")
    updated_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class OpportunityRecord(Base):
    """One row per (pincode, category) opportunity — computed via
    app/scoring.py and persisted here. `data_source` distinguishes rows
    loaded from the curated seed set from rows refreshed live via OSM.
    """

    __tablename__ = "opportunities"
    __table_args__ = (UniqueConstraint("pincode", "category", name="uq_pincode_category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pincode: Mapped[str] = mapped_column(String(6), nullable=False, index=True)
    area: Mapped[str] = mapped_column(String(120), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    population: Mapped[int] = mapped_column(Integer, nullable=False)
    competitors: Mapped[int] = mapped_column(Integer, nullable=False)
    demand_score: Mapped[int] = mapped_column(Integer, nullable=False)
    competition_score: Mapped[int] = mapped_column(Integer, nullable=False)
    gap_score: Mapped[int] = mapped_column(Integer, nullable=False)
    data_source: Mapped[str] = mapped_column(String(30), default="seed")  # seed | live_osm
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class LoginHistory(Base):
    """One row per successful sign-in — powers the admin panel's login
    history view. `user_id` is nullable (SET NULL on delete) so history
    survives even after the account itself is later removed."""

    __tablename__ = "login_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    email: Mapped[str] = mapped_column(String(190), nullable=False, index=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), index=True)


class AdminActionLog(Base):
    """One row per admin action (promote/demote/delete a user, etc.) — an
    audit trail for the admin panel. `target_user_id` is nullable (SET
    NULL on delete) so the log entry survives after the target account is
    itself removed; `target_email` keeps a readable record regardless."""

    __tablename__ = "admin_action_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    admin_email: Mapped[str] = mapped_column(String(190), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # e.g. "promote_admin" | "demote_admin" | "update_name" | "delete_user"
    target_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_email: Mapped[str | None] = mapped_column(String(190), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), index=True)
