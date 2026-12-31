import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers
from ..config import FRONTEND_URL
from ..database import get_db
from ..models import StudentProfile, TeacherProfile, User
from ..schemas import ChangePasswordBody, ForgotPasswordBody, LoginBody, ResetPasswordBody, UserCreate
from ..security import create_token, get_current_user, hash_password, require_roles, verify_password

router = APIRouter(prefix="/api", tags=["auth"])
logger = logging.getLogger("app.auth")

RESET_TTL = timedelta(hours=1)
# Verified against a throwaway hash when the email is unknown, so login timing
# does not reveal which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password")


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)  # SQLite drops tzinfo


@router.post("/auth/login")
def login(body: LoginBody, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(401, "Invalid email or password.")
    return {"token": create_token(user), "user": serializers.user_dict(user)}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return serializers.user_dict(user)


@router.post("/auth/change-password")
def change_password(body: ChangePasswordBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.currentPassword, user.password_hash):
        raise HTTPException(400, "Your current password is not correct.")
    if body.newPassword == body.currentPassword:
        raise HTTPException(400, "Choose a new password that is different from the current one.")
    user.password_hash = hash_password(body.newPassword)
    user.reset_token_hash = None
    user.reset_token_expires = None
    db.commit()
    return {"message": "Password changed."}


@router.post("/auth/forgot-password")
def forgot_password(body: ForgotPasswordBody, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user:
        token = secrets.token_urlsafe(32)
        user.reset_token_hash = _digest(token)
        user.reset_token_expires = datetime.now(timezone.utc) + RESET_TTL
        db.commit()
        # No mail server is configured: the link is written to the server log.
        logger.warning("Password reset link for %s: %s/reset-password?token=%s", user.email, FRONTEND_URL, token)
    # Same answer whether or not the email exists.
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/auth/reset-password")
def reset_password(body: ResetPasswordBody, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.reset_token_hash == _digest(body.token)))
    if not user or not user.reset_token_expires or _aware(user.reset_token_expires) < datetime.now(timezone.utc):
        raise HTTPException(400, "This reset link is invalid or has expired.")
    user.password_hash = hash_password(body.password)
    user.reset_token_hash = None
    user.reset_token_expires = None
    db.commit()
    return {"message": "Password updated. You can now log in."}


# ---------- Admin user management ----------
@router.get("/users")
def list_users(role: str | None = None, _: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.id)
    if role:
        stmt = stmt.where(User.role == role)
    return [serializers.user_dict(u) for u in db.scalars(stmt)]


@router.post("/users", status_code=201)
def create_user(body: UserCreate, _: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists.")
    user = User(name=body.name, email=email, password_hash=hash_password(body.password), role=body.role)
    db.add(user)
    db.flush()
    if body.role == "student":
        db.add(StudentProfile(user_id=user.id))
    elif body.role == "teacher":
        db.add(TeacherProfile(user_id=user.id))
    db.commit()
    return serializers.user_dict(user)


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(400, "You cannot delete your own account.")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found.")
    db.delete(user)
    db.commit()
    return {"message": "Deleted."}
