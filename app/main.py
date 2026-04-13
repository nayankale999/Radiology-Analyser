import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info(f"Starting {settings.app_name}")

    # Initialize provider registry
    from app.providers.registry import get_registry
    registry = get_registry()
    logger.info(f"Registered providers: {registry.list_providers()}")

    # Start scheduler
    from app.statistics.scheduler import setup_scheduler
    scheduler = setup_scheduler()
    scheduler.start()
    logger.info("Statistics scheduler started")

    yield

    # Shutdown
    scheduler.shutdown()
    logger.info(f"{settings.app_name} shutting down")


app = FastAPI(
    title=settings.app_name,
    description="AI-powered radiology analysis platform for hospitals and radiology centers",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Audit middleware
from app.audit.middleware import AuditMiddleware
app.add_middleware(AuditMiddleware)

# API routers
from app.auth.router import router as auth_router
from app.images.router import router as images_router
from app.analysis.router import router as analysis_router
from app.reports.router import router as reports_router
from app.feedback.router import router as feedback_router
from app.statistics.router import router as statistics_router
from app.notifications.router import router as notifications_router
from app.audit.router import router as audit_router

API_PREFIX = "/api/v1"

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(images_router, prefix=API_PREFIX)
app.include_router(analysis_router, prefix=API_PREFIX)
app.include_router(reports_router, prefix=API_PREFIX)
app.include_router(feedback_router, prefix=API_PREFIX)
app.include_router(statistics_router, prefix=API_PREFIX)
app.include_router(notifications_router, prefix=API_PREFIX)
app.include_router(audit_router, prefix=API_PREFIX)

# WebSocket router
from app.notifications.websocket import ws_router
app.include_router(ws_router)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "app": settings.app_name, "version": "0.1.0"}


@app.get("/api/v1/providers/health")
async def providers_health():
    from app.providers.registry import get_registry
    registry = get_registry()
    health = await registry.health_check_all()
    return {"providers": health}
