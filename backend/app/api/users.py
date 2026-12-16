from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import UserCreate, UserResponse, UserUpdate
from app.services.auth_service import create_user_by_admin, list_users, update_user_by_admin

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=List[UserResponse])
def get_users(
    role: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("admin", "maintenance_manager")),
    db: Session = Depends(get_db),
) -> List[UserResponse]:
    # Maintenance managers may list technicians for work order assignment
    if current_user.role == "maintenance_manager":
        role = "technician"
    users = list_users(db, role=role)
    return [UserResponse.model_validate(u) for u in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = create_user_by_admin(db, payload, current_user.id)
    return UserResponse.model_validate(user)


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = update_user_by_admin(db, user_id, payload, current_user.id)
    return UserResponse.model_validate(user)
