from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app import auth
from app.auth import get_current_user
from app.db import get_db
from app.models import (
    AuthResponse,
    AuthUser,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MessageResponse,
    ResetPasswordRequest,
    SignupRequest,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Generic copy shown regardless of whether the email is registered, so the
# endpoint can't be used to enumerate accounts.
_FORGOT_PASSWORD_MESSAGE = (
    "If an account exists for that email, a password reset link has been sent."
)


def _client_ip(request: Request) -> str | None:
    # Respect a reverse proxy's forwarded header if present (e.g. behind
    # nginx/Render/Heroku), falling back to the direct connection.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("/login", response_model=AuthResponse, response_model_by_alias=True)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    token, user = auth.login(
        db,
        payload.email,
        payload.password,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return AuthResponse(
        token=token,
        user=AuthUser(email=user.email, name=user.name, isAdmin=user.is_admin),
    )


@router.post("/signup", response_model=AuthResponse, response_model_by_alias=True)
def signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    token, user = auth.signup(db, payload.email, payload.password, payload.name)
    auth.record_login(
        db, user, ip_address=_client_ip(request), user_agent=request.headers.get("user-agent")
    )
    return AuthResponse(
        token=token,
        user=AuthUser(email=user.email, name=user.name, isAdmin=user.is_admin),
    )


@router.post(
    "/forgot-password", response_model=ForgotPasswordResponse, response_model_by_alias=True
)
def forgot_password(
    payload: ForgotPasswordRequest, db: Session = Depends(get_db)
) -> ForgotPasswordResponse:
    reset_token = auth.request_password_reset(db, payload.email)
    # Demo-only: a real deployment would email `reset_token` and omit it from
    # the response entirely. It's returned here so the reset form can be
    # exercised without a mail provider configured.
    return ForgotPasswordResponse(message=_FORGOT_PASSWORD_MESSAGE, resetToken=reset_token)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    auth.reset_password(db, payload.token, payload.password)
    return MessageResponse(message="Your password has been reset. You can now sign in.")
