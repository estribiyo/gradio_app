import fnmatch
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def parse_ignore_file(file_path: Path) -> list:
    """Lee y analiza un archivo .ragignore, ignorando comentarios y líneas vacías."""
    patterns = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    patterns.append(line)
            return patterns
    except IOError as e:
        logger.warning(f"No se pudo leer el archivo de ignorados {file_path}: {e}")
        return []


def matches_ignore_pattern(file_path: Path, patterns: list) -> bool:
    # Usamos la ruta POSIX para asegurar la compatibilidad con barras inclinadas
    relative_path = file_path.as_posix()

    # Obtener el path del repositorio (la carpeta padre donde reside el .ragignore o la raiz)
    # Buscamos el subdirectorio .git/ en cualquier parte de la ruta.
    # Si la ruta fuera relativa, esto no sería necesario, pero es más robusto para absolutas.

    for pattern in patterns:

        # 1. Lógica de exclusión de Directorios (patrones que terminan en / o /*)
        if pattern.endswith("/*") or pattern.endswith("/"):
            dir_pattern = pattern.rstrip("/*")

            # ⚠️ CAMBIO CRÍTICO: Buscamos que el patrón coincida con el nombre del directorio
            # en cualquier parte de la ruta, asegurando que esté precedido por una barra o sea el inicio.
            # Esto modela mejor cómo Git ignora carpetas sin conocer la raíz.

            # Casos que queremos cubrir:
            # - Si pattern es ".git" o ".git/", queremos ignorar "/ruta/.git/archivo"
            # - Si pattern es "venv", queremos ignorar "/ruta/venv/archivo"

            # Patrón con barra inicial para asegurar que coincide con una carpeta completa y no parte de un nombre:
            path_pattern = "/" + dir_pattern

            if path_pattern in relative_path or relative_path.startswith(dir_pattern):
                logger.debug(
                    f"Excluyendo '{file_path}' por el patrón de directorio: '{pattern}'"
                )
                return True

        # 2. Lógica de fnmatch (globbing)
        if fnmatch.fnmatch(relative_path, pattern):
            logger.debug(f"Excluyendo '{file_path}' por el patrón: '{pattern}'")
            return True

    return False
