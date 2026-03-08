#!/usr/bin/env python

import asyncio
import hashlib
import logging
import os
import re
import zipfile
import json
from collections import deque
from pathlib import Path

from langchain_community.document_loaders import (
    CSVLoader,
    JSONLoader,
    PyPDFLoader,
    TextLoader,
    UnstructuredCHMLoader,
    UnstructuredEPubLoader,
    UnstructuredMarkdownLoader,
    UnstructuredWordDocumentLoader,
    UnstructuredODTLoader,
)
from langchain_unstructured import UnstructuredLoader

from lib.ragignore import parse_ignore_file, matches_ignore_pattern

FILE_LOADERS = {
    ".pdf": PyPDFLoader,
    ".txt": TextLoader,
    ".docx": UnstructuredWordDocumentLoader,
    ".doc": UnstructuredWordDocumentLoader,
    ".md": UnstructuredMarkdownLoader,
    ".epub": UnstructuredEPubLoader,
    ".csv": CSVLoader,
    ".chm": UnstructuredCHMLoader,
    ".odt": UnstructuredODTLoader,
}

# Patrones de exclusión predeterminados, ahora cargados de forma dinámica.
DEFAULT_IGNORE_PATTERNS = [
    ".git/",
    ".ollama/",
    "__pycache__/",
    ".pytest_cache/",
    ".vscode/",
    ".idea/",
    "node_modules/",
    "venv/",
    ".env/",
    ".docker/",
    ".local/",
    ".ipynb_checkpoints/",
    ".gitignore",
    ".gitattributes",
    ".gitkeep",
    ".ragignore",
    ".dockerignore",
    ".DS_Store",
    "*.bak",
    "*.tmp",
    "*.log",
    "*.zip",
    "*.tar.gz",
    "*.rar",
    "*.exe",
    "*.dll",
    "*.so",
    "*.o",
    "*.pyc",
    "*.class",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.lock",
    "*.yml",
    "*.yaml",
    "*.opf",
    "*.css",
    "*.js",
    "*.sh",
    "*.bat",
    "*.cmd",
    "*.DS_Store",
    "*.jpg",
    "*.jpeg",
    "*.png",
    "*.gif",
    "*.bmp",
    "*.mp3",
    "*.mp4",
    "*.avi",
    "*.mov",
    "*.wav",
    "*.webp",
]

# Configura el logger si no está configurado ya
logger = logging.getLogger(__name__)


def get_chunk_hash(path: Path, chunk: str) -> str:
    """
    Calcula un hash único basado en los metadatos del archivo.

    Args:
        path (Path): La ruta del archivo a hashear.
        chunk (str): Identificador del chunk/parte en el archivo.

    Returns:
        str: El hash SHA256 de los metadatos del archivo.
    """
    hasher = hashlib.sha256()

    try:
        # Usa stat() para obtener información de forma eficiente
        stat_info = path.stat()

        # Concatena los metadatos en una única cadena
        metadata_str = f"{path.name}.{chunk}_{stat_info.st_mtime}_{stat_info.st_size}"

        # Actualiza el hasher con los metadatos codificados
        hasher.update(metadata_str.encode("utf-8"))

    except FileNotFoundError:
        logger.warning(
            f"⚠️ Archivo no encontrado '{path}' durante el hashing de metadatos. Puede haber sido eliminado."
        )
        return ""
    except Exception as e:
        logger.error(
            f"💥 Error inesperado al hashear los metadatos del archivo {path}: {e}",
            exc_info=True,
        )
        return ""

    return hasher.hexdigest()


def sanitize_filename(filename: str) -> str:
    """
    Elimina caracteres especiales de un nombre de archivo para hacerlo seguro.
    """
    sanitized = re.sub(r'[\\/:*?"<>|]', "", filename)
    return sanitized.replace(
        " ", "_"
    )  # Opcionalmente, reemplaza espacios por guiones bajos


# Funciones auxiliares para la creación de archivos ZIP
def create_zip_file_sync(file_paths, output_zip_path):
    with zipfile.ZipFile(output_zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for file_path in file_paths:
            zipf.write(file_path, os.path.basename(file_path))


async def create_zip_file_async(file_paths, output_zip_path):
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, create_zip_file_sync, file_paths, output_zip_path)


# def run_async_in_thread(coro, result_queue):
#     """Crea y ejecuta un bucle de eventos en un hilo secundario para una coroutine,
#     almacenando el resultado en una cola."""
#     loop = asyncio.new_event_loop()
#     asyncio.set_event_loop(loop)
#     try:
#         result = loop.run_until_complete(coro)
#         # ⚠️ Pone el resultado en la cola en lugar de en una lista
#         result_queue.put(result)
#         logger.info("Carga de documentos finalizada y resultado puesto en la cola.")
#     finally:
#         loop.close()


def get_hash(file: Path) -> str:
    """
    Calcula un hash SHA256 basado en la ruta, fecha de modificación y tamaño de un archivo.
    Esto evita leer el contenido completo, útil para archivos grandes.

    Args:
        file (Path): Ruta del archivo.

    Returns:
        str: El hash SHA256 en hexadecimal.
    """
    try:
        stat = file.stat()
        data = f"{file.resolve()}|{stat.st_mtime}|{stat.st_size}".encode()
        return hashlib.sha256(data).hexdigest()

    except FileNotFoundError:
        return ""
    except Exception as e:
        logger.error(
            f"Error inesperado al obtener hash para {file}: {e}", exc_info=True
        )
        return ""


class Hashes:
    def __init__(self, filename: Path = None):
        if not filename.name.endswith(".json"):
            filename = filename.with_suffix(".json")
        self.cache_file = filename
        self.hashes = None

    def load(self) -> dict:
        """Carga los hashes de archivos desde el archivo de caché."""
        if not self.cache_file.exists():
            return {}
        try:
            with open(self.cache_file, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error al cargar el caché de hashes, se inicia vacío: {e}")
            return {}

    def update_hash_in_cache(self, file_path_str: str, new_hash: str):
        """
        Actualiza el hash de un único archivo en el caché.
        Lee todo el caché, actualiza el valor y guarda todo de nuevo.
        """
        if self.hashes is None:
            self.hashes = self.load()
        self.hashes[file_path_str] = new_hash
        self.save()

    def save(self, hashes=None):
        """Guarda los hashes de archivos en el archivo de caché."""
        if not hashes:
            hashes = self.hashes
        try:
            with open(self.cache_file, "w") as f:
                json.dump(hashes, f, indent=4)
        except IOError as e:
            logger.error(f"Error al guardar el caché de hashes: {e}")


def determine_files(directorio: Path, hashes: Hashes):
    previous_hashes = hashes.load()
    current_hashes = {}
    all_files_to_check = []
    # La pila almacena (ruta_actual, patrones_heredados)
    temp_stack = deque([(directorio, DEFAULT_IGNORE_PATTERNS)])

    # ⚠️ 1. Prevenir si el directorio raíz está ignorado (es inusual, pero seguro)
    if matches_ignore_pattern(directorio, DEFAULT_IGNORE_PATTERNS):
        logger.warning(
            f"⚠️ El directorio raíz '{directorio}' está ignorado por un patrón por defecto."
        )
        return {}, {}, {}

    while temp_stack:
        current_path, inherited_patterns = temp_stack.popleft()

        # 2. Cargar patrones locales de .ragignore
        ignore_file = current_path.joinpath(".ragignore")
        if ignore_file.is_file():
            local_patterns = parse_ignore_file(ignore_file)
            current_patterns = inherited_patterns + local_patterns
        else:
            current_patterns = inherited_patterns

        # ⚠️ 3. Comprobación de directorio: Si el directorio en sí mismo coincide, lo saltamos.
        #    Esto es CRÍTICO para detener la recursión en, por ejemplo, el directorio .git.
        #    La primera vez que se pasa por aquí, es la raíz, que ya comprobamos arriba.
        #    Después, si current_path es "/mnt/datos/git/apuntes/.git" y el patrón es ".git/",
        #    DEBE coincidir aquí.
        if current_path != directorio and matches_ignore_pattern(
            current_path, inherited_patterns
        ):
            # Solo verifica la coincidencia del directorio *actual*.
            continue

        try:
            for path in current_path.iterdir():
                # 4. Comprobación de archivos/subdirectorios: Chequear antes de añadir a la pila o lista
                if matches_ignore_pattern(path, current_patterns):
                    # logger.debug(f"Saltando por patrón ignorado: {path}")
                    continue

                if path.is_dir():
                    # Añadir a la pila para procesar más tarde con los patrones actualizados
                    # Nota: Los patrones aplicados son los del directorio padre (current_patterns)
                    temp_stack.append((path, current_patterns))
                elif path.is_file():
                    all_files_to_check.append(path)
        except Exception as e:
            logger.error(f"💥 Error al iterar el directorio {current_path}: {e}")

    # 5. Calcular el hash de TODOS los archivos existentes
    for path in all_files_to_check:
        file_path_str = str(path.resolve())
        current_hash = get_hash(path)
        current_hashes[file_path_str] = current_hash

    # 6. Identificar solo los archivos que necesitan procesamiento (nuevos o modificados)
    files_to_process_with_hash = {}
    for file_path_str, current_hash in current_hashes.items():
        if (
            file_path_str not in previous_hashes
            or previous_hashes[file_path_str] != current_hash
        ):
            # Guardamos el hash junto a la ruta para usarlo en el bucle de Gradio
            files_to_process_with_hash[file_path_str] = current_hash

    # Devolvemos los archivos a procesar, y todos los hashes para el reporte y limpieza
    return files_to_process_with_hash, current_hashes, previous_hashes


async def load_file(path: Path):
    if not path.is_file():
        logger.debug(f"Saltando la carga de '{path}' porque no es un archivo.")
        return []
    if str(path).lower().endswith(".pdf"):
        return load_pdf_with_ocr_if_needed(str(path))
    else:
        loader = get_loader(path)
        if not loader:
            logger.warning(f"⚠️ No se encontró cargador válido para el archivo: {path}.")
            return []
        try:
            docs = await asyncio.to_thread(loader.load)
        except Exception as e:
            if "'NoneType' object has no attribute 'decode'" in str(e):
                logger.warning(f"⚠️ Documento inválido o dañado: {path}. Saltando.")
                return []
            if "page_content" in str(e) and "Input should be a valid string" in str(e):
                logger.warning(
                    f"⚠️ Documento '{path.name}' (ruta: {path}) no pudo ser procesado por el cargador. "
                    "Esto puede ocurrir si es un PDF escaneado sin capa de texto o si faltan dependencias OCR. "
                    "El documento será saltado."
                )
                return []
            else:
                logger.error(
                    f"💥 Error inesperado al procesar el archivo {path}: {e}",
                    exc_info=True,
                )
                return []
        return docs


def get_loader(path: Path):
    """
    Obtiene el cargador apropiado para un archivo dado, incluyendo un fallback
    a UnstructuredLoader si la extensión no es reconocida o hay un error.
    """
    file_extension = path.suffix.lower()
    loader_cls = FILE_LOADERS.get(file_extension)
    if loader_cls:
        try:
            if loader_cls == TextLoader:
                return loader_cls(str(path), autodetect_encoding=True)
            elif loader_cls == JSONLoader:
                logger.debug(
                    f"JSONLoader para '{path.name}' puede necesitar un 'jq_schema' específico. "
                    "Intentando con UnstructuredLoader como fallback para mayor robustez."
                )
                return UnstructuredLoader(str(path))
            else:
                return loader_cls(str(path))
        except Exception as e:
            logger.warning(
                f"⚠️ Error intentando cargar '{path}' con {loader_cls.__name__}: {e}. "
                "Intentando con UnstructuredLoader como fallback."
            )
    try:
        loader = UnstructuredLoader(str(path))
        logger.info(f"✨ Usando UnstructuredLoader como fallback para '{path}'.")
        return loader
    except Exception as e:
        logger.warning(
            f"⚠️ No se pudo encontrar un cargador o fallback para el documento '{path}': {e}",
            exc_info=False,
        )
        return None


def detect_document_changes(current_hashes, previous_hashes):
    added = []
    modified = []
    deleted = []

    for path, h in current_hashes.items():
        if path not in previous_hashes:
            added.append(path)
        elif previous_hashes[path] != h:
            modified.append(path)
    for path in previous_hashes:
        if path not in current_hashes:
            deleted.append(path)
    return added, modified, deleted


def load_pdf_with_ocr_if_needed(pdf_path):
    from langchain_community.document_loaders import UnstructuredPDFLoader

    # Primer intento: extracción normal
    # logger.info(f"📜 Leyendo PDF: {pdf_path}")
    try:
        loader = UnstructuredPDFLoader(pdf_path, strategy="fast")
        docs = loader.load()
        # Unir el contenido para comprobar si hay texto significativo
        text = " ".join(
            [
                doc.page_content
                for doc in docs
                if hasattr(doc, "page_content") and doc.page_content
            ]
        ).strip()
        if (
            len(text) > 50
        ):  # Umbral configurable para considerar que hay texto suficiente
            return docs
        else:
            logger.info(
                f"👎 Intentando OCR (bajo contenido de texto) del PDF: {pdf_path}"
            )
    except Exception as e:
        logger.warning(f"⚠️ Intentando OCR ({e}) del PDF: {pdf_path}")

    # Segundo intento: con OCR
    try:
        loader = UnstructuredPDFLoader(
            pdf_path, strategy="ocr_only", ocr_languages="spa+eng"
        )
        docs = loader.load()
        text_after_ocr = " ".join(
            [
                doc.page_content
                for doc in docs
                if hasattr(doc, "page_content") and doc.page_content
            ]
        ).strip()
        if text_after_ocr:
            logger.info(f"🎉 OCR exitoso para PDF '{pdf_path}'.")
            return docs
        else:
            logger.warning(f"⚠️ Ni con OCR se pudo extraer texto de {pdf_path}")
            return []
    except Exception as e:
        logger.error(
            f"💥 Error en el procesamiento OCR para PDF '{pdf_path}': {e}",
            exc_info=True,
        )
        return []
