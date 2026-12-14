"""Explicit PostgreSQL async engine and session factory construction."""

from dataclasses import dataclass
from math import isfinite

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


@dataclass(frozen=True, slots=True)
class DatabasePoolSettings:
    """Bounded per-process PostgreSQL connection pool settings."""

    pool_size: int = 5
    max_overflow: int = 5
    pool_timeout_seconds: float = 30.0
    pool_recycle_seconds: int = 1800

    def __post_init__(self) -> None:
        if type(self.pool_size) is not int or self.pool_size < 1:
            raise ValueError("Database pool_size must be a positive integer.")
        if type(self.max_overflow) is not int or self.max_overflow < 0:
            raise ValueError("Database max_overflow must be a non-negative integer.")
        if (
            type(self.pool_timeout_seconds) not in (int, float)
            or not isfinite(self.pool_timeout_seconds)
            or self.pool_timeout_seconds <= 0
        ):
            raise ValueError("Database pool timeout must be a finite positive number.")
        if type(self.pool_recycle_seconds) is not int or self.pool_recycle_seconds < 1:
            raise ValueError("Database pool recycle must be a positive integer.")


def create_postgres_async_engine(
    database_url: str | URL,
    *,
    pool_settings: DatabasePoolSettings = DatabasePoolSettings(),
) -> AsyncEngine:
    """Create a PostgreSQL-only Psycopg 3 async engine without logging credentials."""
    url = make_url(database_url) if isinstance(database_url, str) else database_url
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("The async persistence adapter requires the PostgreSQL Psycopg 3 driver.")

    return create_async_engine(
        url,
        echo=False,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=pool_settings.pool_size,
        max_overflow=pool_settings.max_overflow,
        pool_timeout=pool_settings.pool_timeout_seconds,
        pool_recycle=pool_settings.pool_recycle_seconds,
    )


def create_async_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    """Create non-expiring AsyncSessions scoped to individual application transactions."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
