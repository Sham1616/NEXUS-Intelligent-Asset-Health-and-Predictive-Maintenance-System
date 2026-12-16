import asyncio
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User
from app.services.auth_service import is_token_revoked
from app.services.notification_service import (
    broadcaster,
    list_notifications,
    mark_all_read,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    notification_type: str
    title: str
    message: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    is_read: bool
    created_at: datetime


@router.get("", response_model=List[NotificationResponse])
def get_my_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[NotificationResponse]:
    rows = list_notifications(db, current_user.id, unread_only=unread_only, limit=limit)
    return [NotificationResponse.model_validate(n) for n in rows]


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def read_notification(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    notif = mark_notification_read(db, notification_id, current_user.id)
    return NotificationResponse.model_validate(notif)


@router.post("/read-all")
def read_all_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    count = mark_all_read(db, current_user.id)
    return {"marked_read": count}


@router.get("/stream")
async def stream_notifications(
    request: Request,
    token: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    raw_token = token
    if not raw_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:]
    if not raw_token:
        raise UnauthorizedError("Missing token for notification stream.")

    try:
        payload = decode_access_token(raw_token)
        if is_token_revoked(db, payload.get("jti")):
            raise UnauthorizedError("Token has been revoked.")
        user_id = int(payload["sub"])
    except Exception as exc:
        raise UnauthorizedError("Invalid stream token.") from exc

    queue = broadcaster.subscribe(user_id)

    async def event_generator():
        try:
            yield "event: connected\ndata: {\"status\": \"connected\"}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: notification\ndata: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broadcaster.unsubscribe(user_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
