import asyncpg
import logging
from ..config import DATABASE_URL

logger = logging.getLogger(__name__)


async def _get_conn():
    return await asyncpg.connect(DATABASE_URL)


async def listar_rag_configs():
    """Devuelve todas las configuraciones RAG como filas para Dataframe."""
    try:
        conn = await _get_conn()
        rows = await conn.fetch(
            "SELECT id, name, qdrant_collection, llm_model, "
            "embedding_model FROM rag_configs ORDER BY name"
        )
        await conn.close()
        filas = [
            [
                r["id"],
                r["name"],
                r["qdrant_collection"],
                r["llm_model"],
                r["embedding_model"],
            ]
            for r in rows
        ]
        return filas, f"✅ {len(filas)} configuraciones encontradas."
    except Exception as e:
        logger.error(f"Error listando RAG configs: {e}")
        return [], f"❌ Error: {e}"


async def cargar_rag_config(rag_id: int):
    """Carga todos los campos de una config para edición."""
    try:
        conn = await _get_conn()
        row = await conn.fetchrow("SELECT * FROM rag_configs WHERE id = $1", rag_id)
        await conn.close()
        if not row:
            return "", "", "", "", "", "❌ Config no encontrada."
        return (
            row["name"],
            row["qdrant_collection"],
            row["system_prompt"],
            row["llm_model"],
            row["embedding_model"],
            f"✅ Config '{row['name']}' cargada.",
        )
    except Exception as e:
        return "", "", "", "", "", f"❌ Error: {e}"


async def guardar_rag_config(
    rag_id, name, collection, system_prompt, llm_model, embedding_model
):
    """Crea o actualiza una configuración RAG."""
    try:
        conn = await _get_conn()
        if rag_id:
            await conn.execute(
                """UPDATE rag_configs
                   SET name=$1, qdrant_collection=$2, system_prompt=$3,
                   llm_model=$4, embedding_model=$5, updated_at=NOW() WHERE id=$6""",
                name,
                collection,
                system_prompt,
                llm_model,
                embedding_model,
                int(rag_id),
            )
            msg = f"✅ Config '{name}' actualizada."
        else:
            await conn.execute(
                """INSERT INTO rag_configs 
                   (name, qdrant_collection, system_prompt, llm_model, embedding_model)
                   VALUES ($1, $2, $3, $4, $5)""",
                name,
                collection,
                system_prompt,
                llm_model,
                embedding_model,
            )
            msg = f"✅ Config '{name}' creada."
        await conn.close()
        filas, _ = await listar_rag_configs()
        return msg, filas
    except Exception as e:
        return f"❌ Error: {e}", []


async def eliminar_rag_config(rag_id: int):
    """Elimina una configuración RAG."""
    try:
        conn = await _get_conn()
        row = await conn.fetchrow("SELECT name FROM rag_configs WHERE id = $1", rag_id)
        if not row:
            await conn.close()
            return "❌ Config no encontrada.", []
        # Desasignar usuarios que la tenían
        await conn.execute(
            "UPDATE users SET rag_config_id = NULL WHERE rag_config_id = $1", rag_id
        )
        await conn.execute("DELETE FROM rag_configs WHERE id = $1", rag_id)
        await conn.close()
        filas, _ = await listar_rag_configs()
        return f"✅ Config '{row['name']}' eliminada.", filas
    except Exception as e:
        return f"❌ Error: {e}", []


async def listar_usuarios():
    """Lista usuarios con su RAG asignado."""
    try:
        conn = await _get_conn()
        rows = await conn.fetch("""SELECT u.telegram_id, u.first_name, u.username,
               COALESCE(r.name, '— sin asignar —') AS rag_name, u.rag_config_id
               FROM users u LEFT JOIN rag_configs r ON u.rag_config_id = r.id
               ORDER BY u.first_name""")
        await conn.close()
        filas = [
            [r["telegram_id"], r["first_name"], r["username"] or "", r["rag_name"]]
            for r in rows
        ]
        return filas, f"✅ {len(filas)} usuarios."
    except Exception as e:
        return [], f"❌ Error: {e}"


async def asignar_rag_a_usuario(telegram_id: int, rag_id):
    """Asigna una config RAG a un usuario."""
    try:
        conn = await _get_conn()
        rag_id_val = int(rag_id) if rag_id else None
        await conn.execute(
            "UPDATE users SET rag_config_id = $1 WHERE telegram_id = $2",
            rag_id_val,
            int(telegram_id),
        )
        await conn.close()
        filas, _ = await listar_usuarios()
        return f"✅ Usuario {telegram_id} actualizado.", filas
    except Exception as e:
        return f"❌ Error: {e}", []
