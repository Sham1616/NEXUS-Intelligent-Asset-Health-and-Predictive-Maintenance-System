from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models.user import RevokedToken, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserCreate, UserResponse, UserUpdate
from app.services.audit_service import record_audit_log


def register_user(db: Session, payload: RegisterRequest) -> User:
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise ConflictError("An account with this email already exists.")

    # Public registration always assigns 'technician' regardless of any client-supplied role
    user = User(
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="technician",
        department=payload.department,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(db, "USER_REGISTERED", "user", str(user.id), user.id, {"role": user.role})
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> TokenResponse:
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password.")
    if not user.is_active:
        raise ForbiddenError("User account is deactivated. Contact an administrator.")

    settings = get_settings()
    token, _jti, _exp = create_access_token(subject=str(user.id), role=user.role)
    record_audit_log(db, "USER_LOGIN", "user", str(user.id), user.id, {"email": user.email})
    db.commit()

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


def logout_token(db: Session, token: str, user_id: int) -> None:
    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        exp_ts = payload.get("exp")
        if jti and exp_ts:
            exists = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
            if not exists:
                db.add(
                    RevokedToken(
                        jti=jti,
                        expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
                    )
                )
    except ValueError:
        pass
    record_audit_log(db, "USER_LOGOUT", "user", str(user_id), user_id)
    db.commit()


def is_token_revoked(db: Session, jti: Optional[str]) -> bool:
    if not jti:
        return False
    return db.query(RevokedToken).filter(RevokedToken.jti == jti).first() is not None


def list_users(db: Session, role: Optional[str] = None) -> List[User]:
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    return query.order_by(User.id.asc()).all()


def create_user_by_admin(db: Session, payload: UserCreate, admin_id: int) -> User:
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise ConflictError("An account with this email already exists.")

    user = User(
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        department=payload.department,
        phone=payload.phone,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        "ADMIN_CREATE_USER",
        "user",
        str(user.id),
        admin_id,
        {"created_email": user.email, "role": user.role},
    )
    db.commit()
    db.refresh(user)
    return user


def update_user_by_admin(db: Session, user_id: int, payload: UserUpdate, admin_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError(f"User {user_id} not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "password" in update_data and update_data["password"]:
        user.hashed_password = hash_password(update_data.pop("password"))
    else:
        update_data.pop("password", None)

    for key, val in update_data.items():
        setattr(user, key, val)

    record_audit_log(
        db,
        "ADMIN_UPDATE_USER",
        "user",
        str(user.id),
        admin_id,
        {"updated_fields": list(update_data.keys())},
    )
    db.commit()
    db.refresh(user)
    return user
