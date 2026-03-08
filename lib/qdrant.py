#!/bin/env python
import hashlib
import logging
import os
import uuid
import httpx

from pathlib import Path
from typing import List, Optional, Dict, Any
from langchain_unstructured import UnstructuredLoader
from langchain_core.documents import Document
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter,
)
from qdrant_client import QdrantClient, models
from qdrant_client.conversions.common_types import CollectionsResponse
from qdrant_client.http.models import (
    Distance,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

from .config import projects, RUNTIME_DIR, QDRANT_URL, get_verify_ssl
from .files import (
    determine_files,
    detect_document_changes,
    Hashes,
)

logger = logging.getLogger(__name__)

OLLAMA_API_BASE = os.getenv("LLM_API_BASE", "http://ollama:11434")
LLM_EMBEDDING_MODEL_NAME = os.getenv("LLM_EMBEDDING_MODEL_NAME", "nomic-embed-text")
CONTEXT_ENRICHMENT = os.getenv("CONTEXT_ENRICHMENT", "true").lower() == "true"
CHUNK_SIZE = 650
CHUNK_OVERLAP = 120

# Parámetros de Embedding
DEFAULT_EMBEDDING_DIM = 768  # nomic-embed-text:latest tiene 768
DEFAULT_DISTANCE = Distance.COSINE

headers_to_split_on = [
    ("#", "titulo"),
    ("##", "subtitulo"),
    ("###", "apartado"),
    ("####", "sección"),
]


def hash_to_uuid_v4(hex_string: str) -> str:
    if len(hex_string) < 32:
        return str(uuid.uuid4())

    data = hex_string[:32]
    uuid_str = (
        data[0:8]
        + "-"
        + data[8:12]
        + "-"
        + "4"
        + data[13:16]  # versión 4
        + "-"
        + "8"
        + data[17:20]  # variante RFC 4122
        + "-"
        + data[20:32]
    )
    return uuid_str


class QdrantDatabase:
    def __init__(
        self,
        url: str,
        ollama_url: str,
        embedding_model: str,
        vector_dim: int = DEFAULT_EMBEDDING_DIM,
    ):
        self.ollama_url = ollama_url
        self.embedding_model = embedding_model
        self.vector_dim = vector_dim
        self.client = QdrantClient(url=url)
        logger.info(f"Conectado a Qdrant en: {url} | Modelo: {embedding_model}")

    async def calculate_embedding(self, text: str) -> List[float]:
        try:
            async with httpx.AsyncClient(timeout=60, verify=get_verify_ssl()) as client:
                r = await client.post(
                    f"{self.ollama_url}/api/embeddings",
                    json={"model": self.embedding_model, "prompt": text},
                )
            r.raise_for_status()
            embedding = r.json()["embedding"]
            if len(embedding) != self.vector_dim:
                self.vector_dim = len(embedding)
            return embedding
        except Exception as e:
            logger.error(f"💥 Error generando embedding ({self.embedding_model}): {e}")
            raise

    def create_collection(self, name: str):
        """Crea una colección nueva (o la recrea si existe)."""
        try:
            if not self.client.collection_exists(name):
                self.client.create_collection(
                    collection_name=name,
                    vectors_config=VectorParams(
                        size=self.vector_dim, distance=DEFAULT_DISTANCE
                    ),
                )
                logger.info(f"✅ Colección '{name}' creada.")
        except Exception as e:
            logger.error(f"💥 No se pudo crear la colección '{name}': {e}")
            raise

    def delete_by_title(self, collection_name: str, title: str):
        """Implementa la lógica de borrar por título (similar a tu código JS)."""
        if not self.get_collection(collection_name):
            logger.warning(
                f"⚠️ Colección '{collection_name}' no existe. Ignorando borrado."
            )
            return

        try:
            self.client.delete(
                collection_name=collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="metadata.title",  # Usamos 'metadata.title' como clave
                            match=MatchValue(value=title),
                        )
                    ]
                ),
            )
            logger.info(f" 🗑️ Puntos antiguos de '{title}' borrados con éxito.")
        except Exception as e:
            logger.error(f"💥 Error al borrar puntos por título: {e}")
            raise

    async def extract_context_metadata(
        self, chunk_text: str, document_text: str, model: str = "llama3"
    ) -> str:
        """
        Llama a Ollama para extraer un contexto breve y conciso del chunk,
        basándose en el documento completo, y devuelve SOLO el texto limpio.
        """
        try:
            prompt = f"""
    <document>
    {document_text}
    </document>
    Aquí está el fragmento que queremos ubicar dentro del documento completo.
    <chunk>
    {chunk_text}
    </chunk>
    Por favor, proporcione un contexto breve y conciso para ubicar este
    fragmento dentro del documento general con el fin de mejorar la
    recuperación del fragmento. Responda solo con el contexto conciso
    y nada más. Omite titular el contexto, así como cualquier marca
    de formato. Debe ser sólo texto limpio.
    """
            async with httpx.AsyncClient(
                timeout=120, verify=get_verify_ssl()
            ) as client:
                r = await client.post(
                    f"{self.ollama_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": prompt,
                        "options": {"num_predict": 100},
                        "stream": False,
                    },
                )
            r.raise_for_status()

            full_response_json = r.json()
            context_text = full_response_json.get("response", "").strip()

            return context_text

        except Exception as e:
            logger.error(f"💥 Error extrayendo contexto con LLM: {e}")
            return ""

    def get_collection(self, name: str) -> Optional[models.CollectionInfo]:
        """Obtiene información de una colección existente."""
        try:
            return self.client.get_collection(collection_name=name)
        except Exception as e:
            logger.error(f"💥 No se pudo leer la colección ({name}): {e}")
            return None

    def get_collection_stats(self, collection: str) -> Dict[str, Any] | None:
        """Obtiene estadísticas de una colección de Qdrant y formatea los datos."""

        try:
            # 1. Obtener la información de la colección
            collection_info = self.get_collection(collection)
            # logger.info(f"Información de colección recibida: {collection_info}")

            if not collection_info:
                return None

            # --- Extracción de datos ---

            # 2. Acceso a contadores y estados
            points_count = collection_info.points_count

            # Acceso a Enums (usando .name)
            status = collection_info.status.name
            optimizer_status = collection_info.optimizer_status.name

            # 3. Acceso a la configuración de vectores (CORRECCIÓN CLAVE)
            embedding_dimensions = 0

            # El log muestra que la estructura es config -> params -> vectors
            vector_params = collection_info.config.params.vectors

            # En esta estructura, vectors es un objeto
            # VectorParams (para colecciones de vector único)
            if vector_params:
                # La dimensión está directamente en el objeto VectorParams
                embedding_dimensions = vector_params.size

            # --- Creación del diccionario de estadísticas ---
            stats = {
                "count": points_count,
                "embedding_dimensions": embedding_dimensions,
                "status": status,
                "optimizer_status": optimizer_status,
            }

            return stats

        except Exception as e:
            logger.error(
                "💥 Error al obtener estadísticas de la colección "
                f"'{collection}' o acceder a sus propiedades: {e}"
            )
            return None

    def list_collections(self) -> CollectionsResponse:
        return self.client.get_collections()

    async def upsert_chunks(
        self, collection: str, chunks: List[Document], batch_size: int = 250
    ):
        """Añade chunks a una colección, incluyendo embedding y payload."""
        if not self.get_collection(collection):
            self.create_collection(collection)

        ids = []
        vectors = []
        payloads = []

        # NOTE: Si necesitas sparse vectors (bm42), la lógica de cálculo y el
        # campo `vectors` en Qdrant deben ser ajustados para el multi-vector.
        # Aquí solo manejamos el vector denso.

        for part, chunk in enumerate(chunks):
            # 1. Calcular el embedding
            emb = await self.calculate_embedding(chunk.page_content)

            # 2. Generar ID único usando HASH y FORZANDO FORMATO UUID
            content_to_hash = (
                f"{chunk.metadata.get('title', 'unknown')}_{part}_{chunk.page_content}"
            )
            # Genera un hash largo
            full_hash = hashlib.sha256(content_to_hash.encode("utf-8")).hexdigest()

            # Convierte el hash largo en un UUID v4 válido para Qdrant
            unique_id = hash_to_uuid_v4(full_hash)

            # 3. Payload (Metadata + Contenido)
            payload = {
                "page_content": chunk.page_content,
                "metadata": {
                    "title": chunk.metadata.get("title", "unknown"),
                    "chunk_number": f"{part + 1} / {len(chunks)}",
                    "source": chunk.metadata.get("source", ""),
                    # Preservar otros metadatos
                    **{
                        k: v
                        for k, v in chunk.metadata.items()
                        if k not in ["source", "title"]
                    },
                },
            }

            ids.append(unique_id)
            vectors.append(emb)
            payloads.append(payload)

            # 4. Upsert por lotes
            if len(ids) >= batch_size:
                self._execute_upsert_batch(collection, ids, vectors, payloads)
                # Reiniciar los lotes después de la inserción
                ids, vectors, payloads = [], [], []

        # 5. Insertar el lote restante
        if ids:
            self._execute_upsert_batch(collection, ids, vectors, payloads)

    def _execute_upsert_batch(self, collection, ids, vectors, payloads):
        """Función auxiliar para ejecutar la llamada
        a la API de Qdrant y manejar errores."""
        try:
            self.client.upsert(
                collection_name=collection,
                points=models.Batch(
                    ids=ids,
                    vectors=vectors,
                    payloads=payloads,
                ),
                wait=True,
            )
            logger.info(f"🧩 {len(ids)} nuevos puntos añadidos en Qdrant (Lote).")
        except Exception as e:
            logger.error(f"💥 Falló la inserción del lote en Qdrant: {e}")


db_handler = None
try:
    db_handler = QdrantDatabase(
        url=QDRANT_URL,
        ollama_url=OLLAMA_API_BASE,
        embedding_model=LLM_EMBEDDING_MODEL_NAME,
    )
except Exception as ex:
    logger.error(f"💥 No embeddings DB connected: {ex}", exc_info=True)


def feed_rag():
    """Ejecuta el flujo completo de RAG Feeder."""
    import asyncio

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(_feed_rag_async())
    finally:
        loop.close()


async def _feed_rag_async():
    """Ejecuta el flujo completo de RAG Feeder."""
    if db_handler is None:
        logger.warning("⚠️ Qdrant no disponible, RAG Feeder abortado.")
        return
    for p in projects:
        logger.info(p)
        # 2. Determinar cambios (usando el retorno triple discutido)
        hashes = Hashes(Path(os.path.join(RUNTIME_DIR, f"{projects[p]}.json")))
        files, current, previous = determine_files(Path(p), hashes)

        files_to_process = files.keys()

        if not files_to_process:
            logger.info(
                "No hay archivos nuevos o modificados "
                f"para procesar en '{projects[p]}'."
            )
        else:
            logger.info(
                f"Encontrados {len(files_to_process)} "
                "archivos nuevos/modificados para procesar."
            )

            # 3. Procesar cada archivo usando la función única
            for file_path_str, current_hash in files.items():
                try:
                    current_hash = await process_single_file(
                        db_handler, projects[p], Path(file_path_str), current_hash
                    )
                    hashes.update_hash_in_cache(file_path_str, current_hash)
                except Exception as e:
                    logger.error(f"💥 Fallo en el flujo RAG. Error: {e}")
                    return ""

        # 4. Manejo de archivos eliminados y limpieza del caché
        added, modified, deleted = detect_document_changes(current, previous)

        if deleted:
            logger.info(
                f" 🗑️ Eliminando {len(deleted)} documentos "
                "borrados del disco de la base de datos."
            )
            for file_path_str in deleted:
                file_title = Path(file_path_str).name
                db_handler.delete_by_title(projects[p], file_title)

        # Limpieza final del archivo de caché:
        hashes.save(current)

    logger.info("🎉 Flujo de RAG Feeder completado exitosamente.")


async def process_single_file(
    vector_db, collection: str, file_path: Path, current_hash: str
) -> str:
    """
    Procesa un único archivo: carga, borra antiguos, chunking, enriquecimiento,
    upsert, y actualiza el hash en el caché.
    """
    file_title = file_path.name

    logger.info(f"📄 Procesando archivo: {file_path.name}")

    # A. Cargar Documento
    loader = UnstructuredLoader(file_path)
    raw_documents = []
    try:
        raw_documents = loader.load()
    except Exception as e:
        logger.error(f"💥 Error cargando {file_path.name}: {e}")
        return ""

    for doc in raw_documents:
        doc.metadata["title"] = file_title
        doc.metadata["source"] = file_path.name

    document_full_text = "\n\n".join([doc.page_content for doc in raw_documents])

    # B. Borrar Antiguos
    # Asegúrate de que QDRANT_COLLECTION sea accesible
    vector_db.delete_by_title(collection, file_title)

    # C. Chunking jerárquico (Markdown + Recursive)
    # ⚠️ Esto asume que 'headers_to_split_on' es accesible
    # globalmente o se pasa como argumento.
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False,
    )
    # ... (código de split por Markdown, luego RecursiveCharacterSplitter)
    # ... (Esto es un placeholder de tu lógica original)
    section_docs = []
    for doc in raw_documents:
        markdown_sections = markdown_splitter.split_text(doc.page_content)
        for section in markdown_sections:
            section.metadata.update(doc.metadata)
            section_docs.append(section)

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ".", "?", "!", ";", " "],
    )
    chunks = text_splitter.split_documents(section_docs)
    logger.info(f"🗃  {file_title} dividido en {len(chunks)} chunks.")

    # D. ENRIQUECIMIENTO DE CONTEXTO
    enriched_chunks = []
    for chunk in chunks:
        if CONTEXT_ENRICHMENT:
            context_summary = await vector_db.extract_context_metadata(
                chunk_text=chunk.page_content, document_text=document_full_text
            )
            if context_summary:
                chunk.metadata["context"] = context_summary
        enriched_chunks.append(chunk)

    # E. Upsert
    await vector_db.upsert_chunks(collection, enriched_chunks)

    return current_hash  # Éxito


if __name__ == "__main__":
    feed_rag()
    print("\nProceso de alimentación de RAG finalizado con éxito.")
