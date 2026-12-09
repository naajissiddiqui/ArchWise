"""Async Neon PostgreSQL connection pool and lifecycle management."""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


def ensure_windows_selector_event_loop() -> None:
    """Ensure Windows uses SelectorEventLoop required by psycopg3 async I/O."""
    if sys.platform.startswith("win"):
        policy = asyncio.get_event_loop_policy()
        selector_cls = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
        if selector_cls is not None and not isinstance(policy, selector_cls):
            asyncio.set_event_loop_policy(selector_cls())


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Uvicorn-compatible event loop factory returning a SelectorEventLoop instance."""
    return asyncio.SelectorEventLoop()


class DatabaseConfigError(RuntimeError):
    """Raised when Neon PostgreSQL connection settings are missing or invalid."""


class DatabaseManager:
    """Manages an async psycopg connection pool for Neon PostgreSQL."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._pool: Optional[AsyncConnectionPool] = None

    @property
    def pool(self) -> AsyncConnectionPool:
        """Return the active AsyncConnectionPool, raising if uninitialized."""
        if self._pool is None:
            raise RuntimeError("Database pool is not initialized. Call open() first.")
        return self._pool

    async def open(self) -> None:
        """Open the async connection pool against Neon PostgreSQL."""
        if self._pool is not None:
            return

        ensure_windows_selector_event_loop()
        dsn = self.settings.effective_database_url
        if not dsn:
            raise DatabaseConfigError(
                "Neon PostgreSQL DATABASE_URL (or PGHOST/PGUSER/PGDATABASE) is not configured. "
                "Set DATABASE_URL in .env to your Neon connection string."
            )

        min_size = 0 if self.settings.is_serverless else self.settings.db_pool_min_size
        max_size = (
            min(max(1, self.settings.db_pool_max_size), 5)
            if self.settings.is_serverless
            else self.settings.db_pool_max_size
        )
        max_idle = 60.0 if self.settings.is_serverless else 180.0

        logger.info(
            "Opening Neon PostgreSQL async connection pool (min=%d, max=%d, serverless=%s)",
            min_size,
            max_size,
            self.settings.is_serverless,
        )
        # autocommit=True, prepare_threshold=None, and check_connection ensure
        # compatibility with AsyncPostgresSaver and Neon serverless idle scaling.
        self._pool = AsyncConnectionPool(
            conninfo=dsn,
            min_size=min_size,
            max_size=max_size,
            timeout=self.settings.db_pool_timeout,
            max_idle=max_idle,
            max_lifetime=600.0,
            reconnect_timeout=30.0,
            check=AsyncConnectionPool.check_connection,
            open=False,
            kwargs={
                "autocommit": True,
                "prepare_threshold": None,
                "row_factory": dict_row,
            },
        )
        await self._pool.open(wait=True)

    async def close(self) -> None:
        """Close the async connection pool cleanly."""
        if self._pool is not None:
            logger.info("Closing Neon PostgreSQL async connection pool.")
            await self._pool.close()
            self._pool = None

    async def health_check(self) -> bool:
        """Verify database connectivity with a lightweight SELECT 1 probe."""
        if self._pool is None:
            return False
        try:
            async with self._pool.connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("SELECT 1 AS ok")
                    row = await cur.fetchone()
                    return bool(row and row.get("ok") == 1)
        except Exception as exc:
            logger.warning("Database health check failed: %s", exc)
            return False

    @asynccontextmanager
    async def connection(self) -> AsyncIterator:
        """Yield a pooled async psycopg connection."""
        if self._pool is None:
            await self.open()
        async with self.pool.connection() as conn:
            yield conn
