import uuid

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.auth.rbac import require_any
from app.db.session import get_session
from app.notifications.service import (
    get_user_notifications,
    mark_all_read,
    mark_read,
    register_ws_connection,
    unregister_ws_connection,
)

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/")
async def list_notifications(
    unread_only: bool = False,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    notifications = await get_user_notifications(
        session, current_user.id, unread_only, limit
    )
    return [
        {
            "id": str(n.id),
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "link": n.link,
            "created_at": n.created_at.isoformat(),
        }
        for n in notifications
    ]


@router.post("/{notification_id}/read")
async def read_notification(
    notification_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    await mark_read(session, notification_id, current_user.id)
    return {"status": "ok"}


@router.post("/read-all")
async def read_all_notifications(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_any),
):
    await mark_all_read(session, current_user.id)
    return {"status": "ok"}
