"""Database connection and session management"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.config import settings

# Create async engine (for FastAPI)
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_size=10,
    max_overflow=20,
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Create sync engine (for Celery)
# Convert asyncpg URL to psycopg2 URL
sync_db_url = settings.database_url.replace('postgresql+asyncpg://', 'postgresql+psycopg2://')
sync_engine = create_engine(
    sync_db_url,
    echo=settings.debug,
    pool_size=10,
    max_overflow=20,
)

# Create sync session factory (for Celery)
SyncSessionLocal = sessionmaker(
    sync_engine,
    class_=Session,
    expire_on_commit=False,
)

# Base class for ORM models
Base = declarative_base()


async def get_db() -> AsyncSession:
    """Dependency for FastAPI endpoints to get database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


def get_sync_db() -> Session:
    """Get synchronous database session for Celery tasks"""
    session = SyncSessionLocal()
    try:
        return session
    finally:
        pass  # Session will be closed by caller
