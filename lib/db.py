import asyncpg
import logging

from pathlib import Path
from .config import DATABASE_URL

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent.parent / "data" / "migrations"


async def get_conn() -> asyncpg.Connection:
    return await asyncpg.connect(DATABASE_URL)


async def run_migrations():
    """
    Ejecuta todas las migraciones pendientes en orden.
    Usa una tabla schema_migrations para trackear cuáles ya se aplicaron.
    """
    conn = await get_conn()
    try:
        # Crear tabla de control si no existe
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename TEXT PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT NOW()
            )
        """)

        # Leer migraciones ya aplicadas
        applied = {
            row["filename"]
            for row in await conn.fetch("SELECT filename FROM schema_migrations")
        }

        # Leer ficheros .sql ordenados
        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

        results = []
        for migration_path in migration_files:
            filename = migration_path.name
            if filename in applied:
                results.append({"file": filename, "status": "skipped", "error": None})
                continue

            sql = migration_path.read_text(encoding="utf-8")
            try:
                async with conn.transaction():
                    await conn.execute(sql)
                    await conn.execute(
                        "INSERT INTO schema_migrations (filename) VALUES ($1)", filename
                    )
                logger.info(f"✅ Migración aplicada: {filename}")
                results.append({"file": filename, "status": "applied", "error": None})
            except Exception as e:
                logger.error(f"💥 Error en migración {filename}: {e}")
                results.append({"file": filename, "status": "error", "error": str(e)})
                break  # Detener en el primer error

        return results

    finally:
        await conn.close()


async def get_migration_status():
    """Devuelve el estado de todas las migraciones."""
    conn = await get_conn()
    try:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename TEXT PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT NOW()
            )
        """)

        applied = {
            row["filename"]: row["applied_at"]
            for row in await conn.fetch(
                "SELECT filename, applied_at FROM schema_migrations ORDER BY applied_at"
            )
        }

        migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

        rows = []
        for path in migration_files:
            filename = path.name
            if filename in applied:
                rows.append([filename, "✅ Aplicada", str(applied[filename])[:19]])
            else:
                rows.append([filename, "⏳ Pendiente", "—"])

        return rows
    finally:
        await conn.close()