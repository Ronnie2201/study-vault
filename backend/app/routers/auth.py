import logging
import smtplib
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..mailer import send_password_reset_email
from ..models import AuthSession, PasswordResetToken, User
from ..schemas import (
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    Token,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from ..security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    hash_password,
    hash_password_reset_token,
    hash_refresh_token,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])
REFRESH_COOKIE_NAME = "studyvault_refresh"
REFRESH_COOKIE_PATH = f"{settings.api_v1_prefix}/auth"


def _set_refresh_cookie(response: Response, user: User, db: Session) -> None:
    token, token_hash = create_refresh_token()
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    db.add(
        AuthSession(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
    )
    db.commit()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
        path=REFRESH_COOKIE_PATH,
    )


def _create_access_token(user: User) -> str:
    return create_access_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    response: Response,
    db: Session = Depends(get_db),
):
    """Register a new user and return access token."""

    # Check if email already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )

    # Create new user with hashed password
    new_user = User(
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        full_name=user_data.full_name,
        fields_of_study=user_data.fields_of_study,
        study_level=user_data.study_level,
        study_year=user_data.study_year,
        institution=user_data.institution,
        interests=user_data.interests,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Generate access token
    access_token = _create_access_token(new_user)
    _set_refresh_cookie(response, new_user, db)

    return Token(access_token=access_token, user=UserResponse.model_validate(new_user))


@router.post("/login", response_model=Token)
async def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Authenticate user and return access token."""

    # Find user by email
    user = db.query(User).filter(User.email == form_data.username).first()

    # Verify password
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Generate access token
    access_token = _create_access_token(user)
    _set_refresh_cookie(response, user, db)

    return Token(access_token=access_token, user=UserResponse.model_validate(user))


@router.post("/refresh", response_model=Token)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Issue a new short-lived access token for a valid browser session."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Refresh session expired; please sign in again",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not refresh_token:
        raise credentials_exception

    session = (
        db.query(AuthSession)
        .filter(AuthSession.token_hash == hash_refresh_token(refresh_token))
        .first()
    )
    if session is None:
        raise credentials_exception

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        db.delete(session)
        db.commit()
        _clear_refresh_cookie(response)
        raise credentials_exception

    user = db.query(User).filter(User.id == session.user_id).first()
    if user is None:
        db.delete(session)
        db.commit()
        _clear_refresh_cookie(response)
        raise credentials_exception

    return Token(
        access_token=_create_access_token(user),
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Revoke the current browser session and clear its refresh cookie."""
    if refresh_token:
        session = (
            db.query(AuthSession)
            .filter(AuthSession.token_hash == hash_refresh_token(refresh_token))
            .first()
        )
        if session is not None:
            db.delete(session)
            db.commit()

    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/password-reset/request", response_model=MessageResponse)
async def request_password_reset(
    request_data: PasswordResetRequest,
    db: Session = Depends(get_db),
):
    """Email a short-lived reset link without revealing whether an account exists."""
    if not all(
        (
            settings.smtp_host,
            settings.smtp_username,
            settings.smtp_password,
            settings.smtp_from_email,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email is not configured.",
        )

    generic_response = MessageResponse(
        message=(
            "If an account exists for that email, a password reset link "
            "will be sent."
        )
    )
    user = db.query(User).filter(User.email == request_data.email).first()
    if user is None:
        return generic_response

    token, token_hash = create_password_reset_token()
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.password_reset_token_expire_minutes
    )
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id
    ).delete(synchronize_session=False)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
    )
    db.commit()

    reset_url = (
        f"{settings.frontend_url.rstrip('/')}/reset-password?"
        f"{urlencode({'token': token})}"
    )
    try:
        await run_in_threadpool(send_password_reset_email, user.email, reset_url)
    except (smtplib.SMTPException, OSError):
        db.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == token_hash
        ).delete(synchronize_session=False)
        db.commit()
        logger.exception("Password reset email delivery failed")

    return generic_response


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    reset_data: PasswordResetConfirm,
    response: Response,
    db: Session = Depends(get_db),
):
    """Consume a valid reset link, update the password, and revoke refresh sessions."""
    reset_token = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash
            == hash_password_reset_token(reset_data.token)
        )
        .with_for_update()
        .first()
    )
    invalid_link = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="This password reset link is invalid or expired.",
    )
    if reset_token is None:
        raise invalid_link

    expires_at = reset_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= datetime.now(UTC):
        db.delete(reset_token)
        db.commit()
        raise invalid_link

    user = db.query(User).filter(User.id == reset_token.user_id).first()
    if user is None:
        db.delete(reset_token)
        db.commit()
        raise invalid_link

    user.hashed_password = hash_password(reset_data.new_password)
    db.query(AuthSession).filter(AuthSession.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id
    ).delete(synchronize_session=False)
    db.commit()
    _clear_refresh_cookie(response)
    return MessageResponse(message="Your password has been reset. You can now sign in.")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current authenticated user's information."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_current_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the current user's profile."""
    for field, value in user_data.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)
    return current_user
