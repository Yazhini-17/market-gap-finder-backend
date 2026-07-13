"""Admin-only endpoints — user management and platform stats.

Every route here is protected by `get_current_admin`, which rejects any
request whose bearer token doesn't belong to an account with
`is_admin = True` (see app/auth.py).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import data
from app.auth import get_current_admin
from app.db import get_db
from app.db_models import AdminActionLog, LoginHistory, OpportunityRecord, Pincode, User
from app.models import (
    AdminActionLogEntry,
    AdminStats,
    AdminUser,
    AdminUserUpdateRequest,
    AuthUser,
    LoginHistoryEntry,
    MessageResponse,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _iso(value) -> str:
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _to_admin_user(user: User) -> AdminUser:
    return AdminUser(
        id=user.id,
        email=user.email,
        name=user.name,
        isAdmin=user.is_admin,
        createdAt=_iso(user.created_at),
    )


def _to_login_entry(row: LoginHistory) -> LoginHistoryEntry:
    return LoginHistoryEntry(
        id=row.id,
        userId=row.user_id,
        email=row.email,
        isAdmin=row.is_admin,
        ipAddress=row.ip_address,
        userAgent=row.user_agent,
        createdAt=_iso(row.created_at),
    )


def _to_action_entry(row: AdminActionLog) -> AdminActionLogEntry:
    return AdminActionLogEntry(
        id=row.id,
        adminId=row.admin_id,
        adminEmail=row.admin_email,
        action=row.action,
        targetUserId=row.target_user_id,
        targetEmail=row.target_email,
        details=row.details,
        createdAt=_iso(row.created_at),
    )


def _log_admin_action(
    db: Session,
    admin: AuthUser,
    action: str,
    target: User | None = None,
    details: str | None = None,
) -> None:
    """Appends a row to admin_action_log. Never raises — an audit-log
    failure should never block the admin action itself."""
    try:
        admin_row = db.query(User).filter(User.email == admin.email).first()
        db.add(AdminActionLog(
            admin_id=admin_row.id if admin_row else None,
            admin_email=admin.email,
            action=action,
            target_user_id=target.id if target else None,
            target_email=target.email if target else None,
            details=details,
        ))
        db.commit()
    except Exception:
        db.rollback()


@router.get("/stats", response_model=AdminStats, response_model_by_alias=True)
def get_stats(
    db: Session = Depends(get_db),
    _admin: AuthUser = Depends(get_current_admin),
) -> AdminStats:
    return AdminStats(
        totalUsers=db.query(User).count(),
        totalAdmins=db.query(User).filter(User.is_admin.is_(True)).count(),
        totalPincodes=db.query(Pincode).count(),
        totalOpportunities=db.query(OpportunityRecord).count(),
        totalDistricts=max(len(data.DISTRICTS) - 1, 0),
        totalCategories=max(len(data.CATEGORIES) - 1, 0),
    )


@router.get("/users", response_model=list[AdminUser], response_model_by_alias=True)
def list_users(
    db: Session = Depends(get_db),
    _admin: AuthUser = Depends(get_current_admin),
) -> list[AdminUser]:
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [_to_admin_user(u) for u in users]


@router.patch("/users/{user_id}", response_model=AdminUser, response_model_by_alias=True)
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(get_current_admin),
) -> AdminUser:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if payload.is_admin is not None:
        if user.email == admin.email and payload.is_admin is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You can't remove your own admin access.",
            )
        if payload.is_admin != user.is_admin:
            user.is_admin = payload.is_admin
            _log_admin_action(
                db, admin,
                action="promote_admin" if payload.is_admin else "demote_admin",
                target=user,
            )

    if payload.name is not None:
        old_name = user.name
        user.name = payload.name.strip() or None
        if user.name != old_name:
            _log_admin_action(
                db, admin, action="update_name", target=user,
                details=f"'{old_name or ''}' -> '{user.name or ''}'",
            )

    db.commit()
    db.refresh(user)
    return _to_admin_user(user)


@router.delete("/users/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: AuthUser = Depends(get_current_admin),
) -> MessageResponse:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.email == admin.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can't delete your own account while signed in.",
        )
    _log_admin_action(db, admin, action="delete_user", target=user)
    db.delete(user)
    db.commit()
    return MessageResponse(message="User deleted.")


@router.get("/login-history", response_model=list[LoginHistoryEntry], response_model_by_alias=True)
def get_login_history(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: AuthUser = Depends(get_current_admin),
) -> list[LoginHistoryEntry]:
    rows = (
        db.query(LoginHistory)
        .order_by(LoginHistory.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_to_login_entry(r) for r in rows]


@router.get("/activity-log", response_model=list[AdminActionLogEntry], response_model_by_alias=True)
def get_activity_log(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: AuthUser = Depends(get_current_admin),
) -> list[AdminActionLogEntry]:
    rows = (
        db.query(AdminActionLog)
        .order_by(AdminActionLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_to_action_entry(r) for r in rows]
