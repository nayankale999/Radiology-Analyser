import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.models import Notification

logger = logging.getLogger(__name__)

# In-memory store for WebSocket connections (per-worker)
_ws_connections: dict[uuid.UUID, list] = {}


async def create_notification(
    session: AsyncSession,
    user_id: uuid.UUID,
    type: str,
    title: str,
    message: str | None = None,
    link: str | None = None,
) -> Notification:
    """Create a notification for a user."""
    notif = Notification(
        user_id=user_id,
        type=type,
        title=title,
        message=message,
        link=link,
    )
    session.add(notif)
    await session.flush()

    # Try to send via WebSocket if connected
    await _send_ws_notification(user_id, {
        "type": type,
        "title": title,
        "message": message,
        "link": link,
    })

    return notif


async def get_user_notifications(
    session: AsyncSession,
    user_id: uuid.UUID,
    unread_only: bool = False,
    limit: int = 50,
) -> list[Notification]:
    """Get notifications for a user."""
    query = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        query = query.where(Notification.is_read == False)

    result = await session.execute(query)
    return result.scalars().all()


async def mark_read(session: AsyncSession, notification_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """Mark a notification as read."""
    await session.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user_id)
        .values(is_read=True)
    )


async def mark_all_read(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Mark all notifications as read for a user."""
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read == False)
        .values(is_read=True)
    )


def register_ws_connection(user_id: uuid.UUID, websocket):
    """Register a WebSocket connection for real-time notifications."""
    if user_id not in _ws_connections:
        _ws_connections[user_id] = []
    _ws_connections[user_id].append(websocket)


def unregister_ws_connection(user_id: uuid.UUID, websocket):
    """Unregister a WebSocket connection."""
    if user_id in _ws_connections:
        _ws_connections[user_id] = [
            ws for ws in _ws_connections[user_id] if ws != websocket
        ]


async def _send_ws_notification(user_id: uuid.UUID, data: dict):
    """Send notification via WebSocket if user is connected."""
    if user_id not in _ws_connections:
        return

    import json
    message = json.dumps(data)
    dead_connections = []

    for ws in _ws_connections[user_id]:
        try:
            await ws.send_text(message)
        except Exception:
            dead_connections.append(ws)

    # Clean up dead connections
    for ws in dead_connections:
        unregister_ws_connection(user_id, ws)


async def notify_analysis_complete(
    session: AsyncSession,
    study_id: uuid.UUID,
    doctor_id: uuid.UUID,
    provider_name: str,
):
    """Send notification when analysis is complete."""
    await create_notification(
        session,
        user_id=doctor_id,
        type="analysis_complete",
        title="Analysis Complete",
        message=f"AI analysis using {provider_name} has completed for study.",
        link=f"/studies/{study_id}",
    )


async def notify_critical_finding(
    session: AsyncSession,
    study_id: uuid.UUID,
    finding_description: str,
    doctor_ids: list[uuid.UUID],
):
    """Send urgent notification for critical findings."""
    for doctor_id in doctor_ids:
        await create_notification(
            session,
            user_id=doctor_id,
            type="critical_finding",
            title="CRITICAL FINDING",
            message=f"Critical finding detected: {finding_description[:200]}",
            link=f"/studies/{study_id}",
        )
