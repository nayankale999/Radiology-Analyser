import hashlib
import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.audit.models import AuditLog
from app.db.session import async_session_factory

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    """Middleware that logs all API requests for compliance audit trail."""

    # Paths to skip logging (health checks, static files)
    SKIP_PATHS = {"/health", "/docs", "/openapi.json", "/redoc", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)

        start_time = time.monotonic()

        # Extract user ID from token if present
        user_id = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                from app.auth.service import decode_access_token
                payload = decode_access_token(auth_header[7:])
                if payload:
                    user_id = uuid.UUID(payload["sub"])
            except Exception:
                pass

        # Hash request body for non-GET requests (don't store PHI)
        body_hash = None
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            try:
                body = await request.body()
                if body:
                    body_hash = hashlib.sha256(body).hexdigest()
            except Exception:
                pass

        # Process request
        response = await call_next(request)

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        # Determine action from path
        action = _path_to_action(request.method, request.url.path)

        # Log asynchronously
        try:
            async with async_session_factory() as session:
                log = AuditLog(
                    user_id=user_id,
                    action=action,
                    resource_type=_path_to_resource(request.url.path),
                    ip_address=request.client.host if request.client else None,
                    user_agent=request.headers.get("User-Agent", "")[:512],
                    request_method=request.method,
                    request_path=str(request.url.path)[:512],
                    request_body_hash=body_hash,
                    response_status=response.status_code,
                    details_json={"elapsed_ms": elapsed_ms},
                )
                session.add(log)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")

        return response


def _path_to_action(method: str, path: str) -> str:
    """Convert HTTP method + path to audit action string."""
    parts = path.strip("/").split("/")
    # e.g., /api/v1/images/upload -> image.upload
    resource = parts[2] if len(parts) > 2 else "unknown"
    action_map = {
        "GET": "read",
        "POST": "create",
        "PUT": "update",
        "PATCH": "update",
        "DELETE": "delete",
    }
    verb = action_map.get(method, method.lower())

    # Special cases
    if "approve" in path:
        verb = "approve"
    elif "upload" in path:
        verb = "upload"
    elif "login" in path:
        return "auth.login"
    elif "register" in path:
        return "auth.register"

    return f"{resource}.{verb}"


def _path_to_resource(path: str) -> str | None:
    """Extract resource type from path."""
    parts = path.strip("/").split("/")
    if len(parts) > 2:
        return parts[2]  # e.g., "images", "reports", "analysis"
    return None
