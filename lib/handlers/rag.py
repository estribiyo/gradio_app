import json
import logging
import os
import time
from pathlib import Path
import gradio as gr
import httpx
from ..qdrant import db_handler, process_single_file
from ..files import determine_files, detect_document_changes, Hashes
from ..qdrant import db_handler
from ..config import get_verify_ssl
import httpx
from ..config import N8N_RAG_WEBHOOK_URL, N8N_RAG_WEBHOOK_TOKEN, get_verify_ssl

logger = logging.getLogger(__name__)


def lista_colecciones():
    if db_handler is None:
        gr.Warning("La base de datos vectorial no está disponible.")
        return gr.update(choices=[], value=None)
    colecciones = []
    try:
        col_list = db_handler.list_collections()
        colecciones = [collection.name for collection in col_list.collections]
        if not colecciones:
            gr.Warning("No hay colecciones disponibles")
        gr.Info(f"Se encontraron {len(colecciones)} colecciones")

    except Exception as e:
        gr.Error(f"Error al listar colecciones: {e}")
        logger.error(e, exc_info=True)
    valor_inicial = colecciones[0] if colecciones else None
    return gr.update(choices=colecciones, value=valor_inicial)


async def load_docs_with_progress(
    directorio: str, collection: str, progress=gr.Progress(track_tqdm=True)
):
    """
    Carga documentos de un directorio, reportando el progreso a Gradio,
    usando caché para procesar solo archivos nuevos o modificados.
    """
    if db_handler is None:
        return "❌ La base de datos vectorial no está disponible."
    hashes = Hashes(Path(os.path.join(".", "data", collection)))
    directorio = Path(directorio)
    files, current, previous = determine_files(directorio, hashes)

    files_processed_count = 0

    tqdm_iterator = progress.tqdm(files.items(), desc="Procesando documentos")

    for file_path_str, current_hash in tqdm_iterator:
        try:
            file_hash = await process_single_file(
                db_handler, collection, file_path_str, current_hash
            )
            hashes.update_hash_in_cache(file_path_str, file_hash)
            files_processed_count += 1
        except Exception as e:
            logger.error(
                f"Fallo crítico al procesar {file_path_str}: {e}", exc_info=True
            )
            continue

    added, modified, deleted = detect_document_changes(current, previous)

    if deleted:
        logger.info(
            f"🗑️ Eliminando {len(deleted)} documentos "
            "borrados del disco de la base de datos."
        )
        for file_path_str in deleted:
            file_title = Path(file_path_str).name
            db_handler.delete_by_title(collection, file_title)

    hashes.save(current)

    return (
        f"¡Carga completada! Procesados {files_processed_count} "
        f"documentos ({len(added)} nuevos, {len(modified)} "
        f"modificados, {len(deleted)} borrados)."
    )


def eliminar_coleccion(nombre_coleccion):
    if db_handler is None:
        gr.Error("La base de datos vectorial no está disponible.")
        return
    try:
        db_handler.delete_collection(nombre_coleccion)
        gr.Info(f"Colección '{nombre_coleccion}' eliminada completamente.")
        lista_colecciones()
    except Exception as e:
        gr.Error(f"No se pudo eliminar la colección '{nombre_coleccion}': {e}")


def obtener_estadisticas_coleccion(nombre_coleccion):
    """Obtiene estadísticas detalladas de una colección"""
    if not nombre_coleccion:
        return "Selecciona una colección para ver estadísticas"

    try:
        stats = db_handler.get_collection_stats(nombre_coleccion)
        if not stats:
            return (
                "No se pudieron obtener estadísticas para "
                f"la colección '{nombre_coleccion}'"
            )

        resultado = ""
        resultado += f"✔️ Points: {stats['count']}\n"
        resultado += f"📄 Status: {stats['status']} ({stats['optimizer_status']})\n"
        resultado += f"🔢 Dimensiones de embedding: {stats['embedding_dimensions']}\n"
        return resultado

    except Exception as e:
        return f"Error al obtener estadísticas: {e}"


def exportar_coleccion_json(nombre_coleccion):
    """Exporta todos los datos de una colección a formato JSON"""
    if db_handler is None:
        return "❌ La base de datos vectorial no está disponible.", None
    if not nombre_coleccion:
        return "Selecciona una colección para exportar", None

    try:
        detalles = db_handler.get_document_details(nombre_coleccion)
        if not detalles:
            return (
                f"No se pudieron obtener datos de la colección '{nombre_coleccion}'",
                None,
            )

        export_data = {
            "collection_name": nombre_coleccion,
            "export_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total_documents": len(detalles.get("documents", [])),
            "documents": [],
        }

        for i in range(len(detalles.get("documents", []))):
            doc_data = {
                "id": detalles["ids"][i] if i < len(detalles["ids"]) else f"doc_{i}",
                "document": (
                    detalles["documents"][i] if i < len(detalles["documents"]) else ""
                ),
                "metadata": (
                    detalles["metadatas"][i]
                    if i < len(detalles.get("metadatas", []))
                    else {}
                ),
                "embedding": (
                    detalles["embeddings"][i]
                    if i < len(detalles.get("embeddings", []))
                    else []
                ),
                "embedding_dimensions": (
                    len(detalles["embeddings"][i])
                    if i < len(detalles.get("embeddings", []))
                    and detalles["embeddings"][i]
                    else 0
                ),
            }
            export_data["documents"].append(doc_data)

        filename = f"/tmp/{nombre_coleccion}_export_{int(time.time())}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        return (
            "✅ Colección exportada exitosamente: "
            f"{len(export_data['documents'])} documentos",
            filename,
        )

    except Exception as e:
        return f"Error al exportar colección: {e}", None


async def responder_chat_rag(chatmessage, history_state, rag_config):
    if not chatmessage:
        return history_state, "", history_state

    if not rag_config:
        error = "❌ Selecciona una configuración RAG antes de chatear."
        history = history_state + [
            {"role": "user", "content": chatmessage},
            {"role": "assistant", "content": error},
        ]
        return history, "", history

    try:
        async with httpx.AsyncClient(timeout=300, verify=get_verify_ssl()) as client:
            resp = await client.post(
                N8N_RAG_WEBHOOK_URL,
                json={
                    "message": chatmessage,
                    "collection": rag_config["qdrant_collection"],
                    "system_prompt": rag_config["system_prompt"],
                    "chat_id": abs(hash(rag_config["name"])) % 1000000,
                    "user_id": 0,
                },
                headers=(
                    {"Authorization": N8N_RAG_WEBHOOK_TOKEN}
                    if N8N_RAG_WEBHOOK_TOKEN
                    else {}
                ),
            )
            resp.raise_for_status()
            data = resp.json()
            # El webhook devuelve lista o dict
            if isinstance(data, list):
                respuesta = data[0].get("text", data[0].get("output", "Sin respuesta"))
            else:
                respuesta = data.get("text", data.get("output", "Sin respuesta"))

        history = history_state + [
            {"role": "user", "content": chatmessage},
            {"role": "assistant", "content": respuesta},
        ]
        return history, "", history

    except Exception as e:
        logger.error(f"Error en chat RAG: {e}", exc_info=True)
        error = f"❌ Error: {e}"
        history = history_state + [
            {"role": "user", "content": chatmessage},
            {"role": "assistant", "content": error},
        ]
        return history, "", history


def new_collection(new_col_txt_value):
    """Guarda la colección y resetea la UI."""
    db_handler.create_collection(new_col_txt_value)

    gr.Info(f"Colección '{new_col_txt_value}' creada y lista para usar.")

    btn_visible = gr.Button(visible=True)
    row_oculta = gr.Row.update(visible=False)

    actualizaciones_dropdown = lista_colecciones()

    return row_oculta, btn_visible, actualizaciones_dropdown


def inspeccionar_coleccion(db, collection_name):
    try:
        if not db.get_collection(collection_name):
            return "Colección no encontrada", None

        scroll_result, _ = db.client.scroll(
            collection_name=collection_name,
            limit=50,
            with_payload=True,
            with_vectors=True,
        )

        logger.info(scroll_result)

        data = []
        for point in scroll_result:
            payload = point.payload or {}

            doc_content = payload.get("document_content", "N/A")

            embedding_dim = len(point.vector) if point.vector else 0

            data.append(
                (
                    point.id,
                    payload.get("source", "N/A"),
                    (
                        doc_content[:100] + "..."
                        if len(doc_content) > 100
                        else doc_content
                    ),
                    embedding_dim,
                    str(payload),
                )
            )

        return "Inspección exitosa", data

    except Exception as e:
        logger.error(f"Error al inspeccionar la colección '{collection_name}': {e}")
        return f"Error: {e}", None
