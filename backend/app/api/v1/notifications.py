from fastapi import APIRouter, Depends, HTTPException

from app.core.clock import utcnow
from app.core.deps import CurrentUser, DbSession
from app.models.notification import Notification
from app.schemas.common import Message
from app.schemas.notification import NotificationOut, NotificationQuery, UnreadCountOut
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(user: CurrentUser, db: DbSession, query: NotificationQuery = Depends()):
    return notification_service.list_for_user(
        db, user.id, query.unread_only, query.size, query.offset
    )


@router.get("/unread-count", response_model=UnreadCountOut)
def unread_count(user: CurrentUser, db: DbSession):
    return {"unread_count": notification_service.unread_count(db, user.id)}


@router.post("/{notification_id}/read", response_model=Message)
def mark_notification_read(notification_id: int, user: CurrentUser, db: DbSession):
    if not notification_service.mark_read(db, user.id, notification_id):
        raise HTTPException(404, "Notification not found.")
    return Message(detail="Notification marked as read.")


@router.post("/read-all", response_model=Message)
def mark_all_notifications_read(user: CurrentUser, db: DbSession):
    count = notification_service.mark_all_read(db, user.id)
    return Message(detail=f"{count} notification(s) marked as read.")
