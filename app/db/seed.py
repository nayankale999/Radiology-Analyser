"""Seed the database with initial data."""

import asyncio
import logging

from sqlalchemy import select

from app.auth.models import User, UserRole
from app.auth.service import hash_password
from app.db.session import async_session_factory, engine
from app.db.base import Base

logger = logging.getLogger(__name__)


async def create_tables():
    """Create all tables (for development only - use Alembic in production)."""
    # Import all models to register them with Base
    import app.auth.models
    import app.images.models
    import app.analysis.models
    import app.reports.models
    import app.feedback.models
    import app.statistics.models
    import app.audit.models
    import app.notifications.models

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created")


async def seed_admin_user():
    """Create default admin user if not exists."""
    async with async_session_factory() as session:
        result = await session.execute(
            select(User).where(User.email == "admin@radiology.local")
        )
        if result.scalar_one_or_none() is not None:
            logger.info("Admin user already exists")
            return

        admin = User(
            email="admin@radiology.local",
            hashed_password=hash_password("admin123"),  # Change in production!
            full_name="System Administrator",
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(admin)

        # Create a demo doctor
        doctor = User(
            email="doctor@radiology.local",
            hashed_password=hash_password("doctor123"),  # Change in production!
            full_name="Dr. Demo Radiologist",
            role=UserRole.DOCTOR,
            specialty="General Radiology",
            is_active=True,
        )
        session.add(doctor)

        # Create a demo technician
        tech = User(
            email="tech@radiology.local",
            hashed_password=hash_password("tech123"),  # Change in production!
            full_name="Demo Technician",
            role=UserRole.TECHNICIAN,
            is_active=True,
        )
        session.add(tech)

        await session.commit()
        logger.info("Seed users created: admin, doctor, technician")


async def run_seed():
    """Run all seed operations."""
    await create_tables()
    await seed_admin_user()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_seed())
