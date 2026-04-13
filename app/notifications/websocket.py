import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth.service import decode_access_token
from app.notifications.service import register_ws_connection, unregister_ws_connection

ws_router = APIRouter()


@ws_router.websocket("/ws/notifications")
async def websocket_notifications(websocket: WebSocket):
    """WebSocket endpoint for real-time notifications."""
    await websocket.accept()

    # Authenticate via query param or first message
    token = websocket.query_params.get("token")
    if not token:
        try:
            data = await websocket.receive_json()
            token = data.get("token")
        except Exception:
            await websocket.close(code=4001, reason="Authentication required")
            return

    payload = decode_access_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="Invalid token")
        return

    user_id = uuid.UUID(payload["sub"])
    register_ws_connection(user_id, websocket)

    try:
        await websocket.send_json({"type": "connected", "message": "Connected to notifications"})

        # Keep connection alive
        while True:
            data = await websocket.receive_text()
            # Handle ping/pong or other client messages
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        unregister_ws_connection(user_id, websocket)
