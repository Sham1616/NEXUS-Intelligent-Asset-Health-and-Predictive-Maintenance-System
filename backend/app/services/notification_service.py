import asyncio
import json
from typing import Dict, List, Optional, Set

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.notification import Notification
from app.models.user import User


class NotificationBroadcaster:
    """In-process pub/sub broadcaster for real-time Server-Sent Events (SSE)."""

    def __init__(self) -> None:
        self._subscribers: Dict[int, Set[asyncio.Queue]] = {}

    def subscribe(self, user_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self._subscribers.setdefault(user_id, set()).add(q)
        return q

    def unsubscribe(self, user_id: int, q: asyncio.Queue) -> None:
        if user_id in self._subscribers:
            self._subscribers[user_id].discard(q)
            if not self._subscribers[user_id]:
                del self._subscribers[user_id]

    def publish(self, user_id: int, payload: dict) -> None:
        queues = self._subscribers.get(user_id)
        if not queues:
            return
        data = json.dumps(payload)
        for q in list(queues):
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                pass


broadcaster = NotificationBroadcaster()


def create_notification_for_user(
    db: Session,
    user_id: int,
    notification_type: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    dedup_key: Optional[str] = None,
) -> Optional[Notification]:
    if dedup_key:
        existing_unread = (
            db.query(Notification)
            .filter(
                Notification.user_id == user_id,
                Notification.dedup_key == dedup_key,
                Notification.is_read.is_(False),
            )
            .first()
        )
        if existing_unread:
            return existing_unread

    notif = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        dedup_key=dedup_key,
        is_read=False,
    )
    db.add(notif)
    db.flush()

    broadcaster.publish(
        user_id,
        {
            "id": notif.id,
            "notification_type": notif.notification_type,
            "title": notif.title,
            "message": notif.message,
            "entity_type": notif.entity_type,
            "entity_id": notif.entity_id,
        },
    )
    return notif


def create_notifications_for_roles(
    db: Session,
    roles: List[str],
    notification_type: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    dedup_key: Optional[str] = None,
) -> None:
    users = (
        db.query(User)
        .filter(User.role.in_(roles), User.is_active.is_(True))
        .all()
    )
    for u in users:
        create_notification_for_user(
            db=db,
            user_id=u.id,
            notification_type=notification_type,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
            dedup_key=dedup_key,
        )


def list_notifications(
    db: Session, user_id: int, unread_only: bool = False, limit: int = 30
) -> List[Notification]:
    query = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).limit(limit).all()


def mark_notification_read(db: Session, notification_id: int, user_id: int) -> Notification:
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user_id)
        .first()
    )
    if not notif:
        raise NotFoundError(f"Notification {notification_id} not found.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


def mark_all_read(db: Session, user_id: int) -> int:
    count = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .update({"is_read": True})
    )
    db.commit()
    return int(count)
