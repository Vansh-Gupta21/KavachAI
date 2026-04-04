from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy import String, DateTime, pool, NullPool
from datetime import datetime
import uuid
from config import settings

# Create declarative base for models - Modern SQLAlchemy 2.0 style
class Base(AsyncAttrs, DeclarativeBase):
    """Base model class with common fields"""
    id: Mapped[str] = mapped_column(
        String(36), 
        primary_key=True, 
        default=lambda: str(uuid.uuid4())
    )
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, 
        onupdate=datetime.utcnow
    )

# Create async engine with NullPool for pgbouncer compatibility
# NullPool disables SQLAlchemy connection pooling (connections closed after use)
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=True,
    poolclass=NullPool,
    # Disable prepared statement cache for pgbouncer compatibility
    connect_args={
        "prepared_statement_cache_size": 0,
        "statement_cache_size": 0,
        "command_timeout": 60
    }
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# Dependency for FastAPI routes
async def get_db() -> AsyncSession:
    """
    Dependency function to get async database session.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
