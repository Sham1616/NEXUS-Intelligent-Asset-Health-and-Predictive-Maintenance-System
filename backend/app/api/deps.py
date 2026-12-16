from typing import Optional
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User
from app.services.auth_service import is_token_revoked

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise UnauthorizedError("Authentication token is missing.")

    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise UnauthorizedError("Invalid or expired authentication token.") from exc

    if is_token_revoked(db, payload.get("jti")):
        raise UnauthorizedError("Session token has been logged out. Please log in again.")

    user_id_raw = payload.get("sub")
    if not user_id_raw:
        raise UnauthorizedError("Token payload is missing subject.")

    try:
        user_id = int(user_id_raw)
    except ValueError as exc:
        raise UnauthorizedError("Invalid subject in token.") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise UnauthorizedError("User account not found or inactive.")
    return user


def require_roles(*allowed_roles: str):
    def _role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise ForbiddenError(
                f"Access denied. Required role: {', '.join(allowed_roles)}."
            )
        return current_user

    return _role_checker
