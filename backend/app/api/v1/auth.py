from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_token_jti
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    verify_password,
)
from app.models.progress import StudyPlan
from app.models.user import PasswordResetToken, RevokedToken, User, UserPreference
from app.schemas.common import (
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PreferencesUpdateRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User, prefs: UserPreference | None) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "current_level": user.current_level,
        "created_at": user.created_at.isoformat(),
        "preferences": {
            "show_furigana": prefs.show_furigana if prefs else True,
            "show_romaji": prefs.show_romaji if prefs else False,
            "explanation_language": prefs.explanation_language if prefs else "en",
            "daily_goal_minutes": prefs.daily_goal_minutes if prefs else 60,
            "target_jlpt_level": prefs.target_jlpt_level if prefs else "N5",
            "current_lesson_number": prefs.current_lesson_number if prefs else 1,
            "ai_tutor_level": prefs.ai_tutor_level if prefs else "beginner",
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="learner",
    )
    db.add(user)
    db.flush()

    prefs = UserPreference(user_id=user.id)
    plan = StudyPlan(user_id=user.id)
    db.add_all([prefs, plan])
    db.commit()
    db.refresh(user)
    db.refresh(prefs)

    token = create_access_token(str(user.id))
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user, prefs)}


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    token = create_access_token(str(user.id))
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user, prefs)}


@router.post("/logout")
def logout(
    jti: str | None = Depends(get_token_jti),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if jti and not db.scalar(select(RevokedToken).where(RevokedToken.jti == jti)):
        db.add(RevokedToken(jti=jti))
        db.commit()
    return {"status": "logged_out"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    return _serialize_user(current_user, prefs)


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.current_level is not None:
        current_user.current_level = payload.current_level.strip()
    db.commit()
    db.refresh(current_user)
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    return _serialize_user(current_user, prefs)


@router.patch("/preferences")
def update_preferences(
    payload: PreferencesUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    if not prefs:
        prefs = UserPreference(user_id=current_user.id)
        db.add(prefs)

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(prefs, field, value)

    # Keep StudyPlan synchronized with preference changes
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == current_user.id))
    if plan:
        if payload.daily_goal_minutes is not None:
            plan.daily_target_minutes = payload.daily_goal_minutes
        if payload.target_jlpt_level is not None:
            plan.target_jlpt_level = payload.target_jlpt_level
        if payload.current_lesson_number is not None:
            plan.current_lesson_number = payload.current_lesson_number

    db.commit()
    db.refresh(prefs)
    return _serialize_user(current_user, prefs)


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email))
    settings = get_settings()
    resp: dict = {"message": "If an account exists for that email, a password reset token has been generated."}
    if user:
        token = generate_reset_token()
        reset = PasswordResetToken(
            user_id=user.id,
            token=token,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(reset)
        db.commit()
        if settings.APP_ENV in ("development", "test"):
            resp["dev_reset_token"] = token
    return resp


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Session = Depends(get_db)):
    reset = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token == payload.token,
            PasswordResetToken.used.is_(False),
        )
    )
    if not reset or reset.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    user = db.get(User, reset.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.hashed_password = hash_password(payload.new_password)
    reset.used = True
    db.commit()
    return {"message": "Password updated successfully. You may now log in."}
