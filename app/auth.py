"""Authentication for the MarketGap API.

Accounts are persisted in MySQL (the `users` table — see
database/schema.sql / app/db_models.py) with salted PBKDF2 password
hashes; plaintext passwords are never stored.

Sign in issues a short-lived signed JWT. Forgot-password issues a second,
purpose-scoped JWT ("pwreset") with its own short expiry instead of storing
reset tokens in the database, so there's nothing extra to persist or
garbage collect — the token itself carries its own expiry.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.db import get_db
from app.db_models import LoginHistory, User
from app.models import AuthUser

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_SECONDS = 60 * 60 * 12  # 12 hours
RESET_TOKEN_EXPIRY_SECONDS = 60 * 15  # 15 minutes

_bearer_scheme = HTTPBearer(auto_error=False)

# Seeded on startup so the frontend's demo credentials work out of the box
# against real login checks, without needing to sign up first.
DEMO_EMAIL = "demo@marketgap.in"
DEMO_PASSWORD = "demo1234"

# Seeded on startup so the login page's Admin Panel has a working account
# out of the box. Override ADMIN_EMAIL / ADMIN_PASSWORD via environment
# variables (set these in Render's dashboard) to use real credentials
# instead of the fallback demo values below. If ADMIN_PASSWORD already
# matches what's in the database, seeding is a no-op; if you change the
# env var, the password is reset to the new value on the next startup.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@marketgap.in")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "MarketGap@Admin1")


# ── Password hashing ─────────────────────────────────────────────────────

def _hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return digest.hex(), salt


def _verify_password(password: str, password_hash: str, salt: str) -> bool:
    candidate, _ = _hash_password(password, salt)
    return hmac.compare_digest(candidate, password_hash)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == _normalize_email(email)).first()


# ── Tokens ────────────────────────────────────────────────────────────────

def create_token(email: str) -> str:
    payload = {"sub": _normalize_email(email), "purpose": "auth", "exp": int(time.time()) + JWT_EXPIRY_SECONDS}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _create_reset_token(email: str) -> str:
    payload = {
        "sub": _normalize_email(email),
        "purpose": "pwreset",
        "exp": int(time.time()) + RESET_TOKEN_EXPIRY_SECONDS,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _decode_token(token: str, expected_purpose: str) -> str:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("purpose") != expected_purpose:
            raise JWTError("Unexpected token purpose")
        return payload["sub"]
    except (JWTError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        )


# ── Public auth operations ───────────────────────────────────────────────

def signup(db: Session, email: str, password: str, name: Optional[str]) -> tuple[str, User]:
    key = _normalize_email(email)
    if _get_user_by_email(db, key) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Try signing in instead.",
        )
    password_hash, salt = _hash_password(password)
    user = User(
        email=key,
        name=name.strip() if name else None,
        password_hash=password_hash,
        password_salt=salt,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return create_token(key), user


def login(
    db: Session,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> tuple[str, User]:
    user = _get_user_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No account found for this email. Try registering first.",
        )
    if not _verify_password(password, user.password_hash, user.password_salt):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password. Please try again.",
        )
    record_login(db, user, ip_address=ip_address, user_agent=user_agent)
    return create_token(user.email), user


def record_login(
    db: Session,
    user: User,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """Appends a row to login_history. Never raises — a logging failure
    should never block a user from signing in."""
    try:
        db.add(LoginHistory(
            user_id=user.id,
            email=user.email,
            is_admin=user.is_admin,
            ip_address=ip_address,
            user_agent=(user_agent[:255] if user_agent else None),
        ))
        db.commit()
    except Exception:
        db.rollback()


def request_password_reset(db: Session, email: str) -> Optional[str]:
    """Returns a reset token if the email is registered, else None.

    Callers should return the same generic response regardless of the
    result, so as not to leak which emails are registered.
    """
    user = _get_user_by_email(db, email)
    if user is None:
        return None
    return _create_reset_token(user.email)


def reset_password(db: Session, token: str, new_password: str) -> None:
    email = _decode_token(token, expected_purpose="pwreset")
    user = _get_user_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
        )
    password_hash, salt = _hash_password(new_password)
    user.password_hash = password_hash
    user.password_salt = salt
    db.commit()


def seed_demo_user(db: Session) -> None:
    """Idempotently ensures the demo account exists so the frontend's
    demo credentials always work, even after a fresh database."""
    if _get_user_by_email(db, DEMO_EMAIL) is not None:
        return
    password_hash, salt = _hash_password(DEMO_PASSWORD)
    db.add(User(
        email=_normalize_email(DEMO_EMAIL),
        name="Demo User",
        password_hash=password_hash,
        password_salt=salt,
    ))
    db.commit()


def seed_admin_user(db: Session) -> None:
    """Idempotently ensures the configured admin account (ADMIN_EMAIL /
    ADMIN_PASSWORD env vars, falling back to demo values) exists and has
    admin rights, so the Admin Panel has a working account on every
    startup — even on a fresh database, and even after the underlying
    MySQL instance was swapped (e.g. moving from local MySQL to a
    Railway-hosted database) and the row was lost. Re-applies the
    configured password on every startup so rotating ADMIN_PASSWORD in
    Render's dashboard and redeploying always takes effect."""
    password_hash, salt = _hash_password(ADMIN_PASSWORD)
    existing = _get_user_by_email(db, ADMIN_EMAIL)
    if existing is not None:
        existing.is_admin = True
        existing.password_hash = password_hash
        existing.password_salt = salt
        db.commit()
        return
    db.add(User(
        email=_normalize_email(ADMIN_EMAIL),
        name="Admin",
        password_hash=password_hash,
        password_salt=salt,
        is_admin=True,
    ))
    db.commit()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    email = _decode_token(credentials.credentials, expected_purpose="auth")
    user = _get_user_by_email(db, email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthUser(email=user.email, name=user.name, isAdmin=user.is_admin)


def get_current_admin(current: AuthUser = Depends(get_current_user)) -> AuthUser:
    """Same as get_current_user, but rejects non-admin accounts. Use this as
    the dependency for any route that should be restricted to admins."""
    if not current.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return current


def require_admin(current_user: AuthUser = Depends(get_current_user)) -> AuthUser:
    """Dependency that gates admin-only endpoints. Reuses get_current_user's
    token validation, then additionally requires the account to be flagged
    as an admin in the database."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required.",
        )
    return current_user
