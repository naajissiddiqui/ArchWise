"""Idempotent SQL schema migration runner for Neon PostgreSQL."""

import logging
from pathlib import Path

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.db.connection import DatabaseManager

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split a migration SQL script into individual non-empty SQL statements."""
    lines = [
        line
        for line in sql_text.splitlines()
        if not line.strip().startswith("--")
    ]
    cleaned = "\n".join(lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


async def run_migrations(db_manager: DatabaseManager) -> list[str]:
    """Apply pending SQL migrations and initialize LangGraph PostgreSQL checkpoint tables.

    Returns:
        List of migration version filenames applied during this call.
    """
    applied_now: list[str] = []

    async with db_manager.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            await cur.execute("SELECT version FROM schema_migrations")
            rows = await cur.fetchall()
            already_applied = {row["version"] for row in rows}

        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
        for sql_file in migration_files:
            version = sql_file.name
            if version in already_applied:
                continue

            sql_text = sql_file.read_text(encoding="utf-8")
            statements = _split_sql_statements(sql_text)
            logger.info(
                "Applying Neon PostgreSQL migration %s (%d statements)",
                version,
                len(statements),
            )
            async with conn.transaction():
                async with conn.cursor() as cur:
                    for statement in statements:
                        await cur.execute(statement)
                    await cur.execute(
                        "INSERT INTO schema_migrations (version) VALUES (%s)",
                        (version,),
                    )
            applied_now.append(version)

        # Initialize LangGraph's official PostgreSQL checkpoint tables in Neon
        checkpointer = AsyncPostgresSaver(db_manager.pool)
        await checkpointer.setup()

    logger.info(
        "Database schema initialization complete (newly applied migrations: %s).",
        applied_now or "none",
    )
    return applied_now
