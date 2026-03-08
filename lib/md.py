# Markdown plaintext extractor
import logging
import os
import re
import subprocess
from io import StringIO
from typing import Optional

import fitz
from markdown import Markdown
from pdf2image import convert_from_path
from pytesseract import pytesseract
from markitdown import MarkItDown

from .config import PANDOC_EXTS, CONFIG_DIR
from .text import replace_roman_numerals_with_ordinals

logger = logging.getLogger(__name__)


def parse_rules(rules_str):
    """Convierte una cadena de reglas en una lista de tuplas (patrón, reemplazo)."""
    rules = []
    for line in rules_str.splitlines():
        line = line
        if not line or line.startswith("#"):
            continue
        try:
            pattern, replacement = line.split("|||", 1)
            rules.append((pattern, replacement))
        except ValueError:
            continue
    return rules


def get_regex_profiles():
    """Busca y devuelve una lista de perfiles de regex existentes, incluyendo 'default'."""
    files = [f for f in os.listdir(CONFIG_DIR) if f.endswith(".regex")]
    profiles = [os.path.splitext(f)[0] for f in files]
    return profiles


def clean_markdown_from_pdf(pdf_file, perfiles_regex) -> str:
    """
    Convierte un archivo PDF a Markdown y limpia el contenido
    exclusivamente con las reglas del perfil de regex seleccionado.
    """
    if pdf_file is None:
        raise Exception("Por favor, sube un archivo PDF")

    try:
        # 1. Convertir PDF a Markdown
        md = MarkItDown(enable_plugins=True)
        result = md.convert(pdf_file.name)
        text_content = result.text_content

        # 2. Obtener las reglas del perfil
        rules_str = ""
        try:
            with open(os.path.join(CONFIG_DIR, f"{perfiles_regex}.regex"), "r") as f:
                rules_str = f.read()
        except FileNotFoundError:
            raise Exception(f"No se encontró el perfil '{perfiles_regex}'.")

        rules_to_apply = parse_rules(rules_str)

        # 3. Aplicar reglas personalizadas
        cleaned_text = text_content
        for pattern, replacement in rules_to_apply:
            logger.info(f"Aplicando regla: {pattern} -> {replacement}")
            try:
                cleaned_text = re.sub(pattern, replacement, cleaned_text)
            except re.error as e:
                raise Exception(f"Error en la expresión regular '{pattern}': {e}")
        return cleaned_text

    except Exception as e:
        raise Exception(f"Ha ocurrido un error inesperado: {e}")


def unmark_element(element, stream=None):
    if stream is None:
        stream = StringIO()
    if element.text:
        stream.write(element.text)
    for sub in element:
        unmark_element(sub, stream)
    if element.tail:
        stream.write(element.tail)
    return stream.getvalue()


Markdown.output_formats["html"] = unmark_element
_md = Markdown(output_format="html")
_md.stripTopLevelTags = False


def unmark(text):
    return _md.convert(text)


def convert_from_pdf(file_path: str) -> str:
    images = convert_from_path(file_path)
    text = ""
    for image in images:
        text += pytesseract.image_to_string(image)
    return text


def convert_to_text(file_path: str) -> list[dict[str, str]] | None:
    # 1. Convertir el documento a Markdown
    md = markdown_for_tts(file_path)

    if md:
        # 2. Dividir el texto en secciones
        return split_text_by_headers(md)
    else:
        return None


def split_text_by_headers(markdown_text: str) -> list[dict[str, str]]:
    """
    Divide un texto en formato Markdown en secciones basándose en los encabezados.
    Devuelve una lista de diccionarios con el título y el contenido de cada sección.
    """
    sections = []

    # Patrón para encontrar cualquier tipo de encabezado Markdown (#, ##, ###, etc.)
    # Esto también captura el texto que sigue al encabezado.
    header_pattern = re.compile(r"^(#+)\s+(.*?)$", re.MULTILINE)

    matches = list(header_pattern.finditer(markdown_text))

    if not matches:
        # Si no se encuentran encabezados, todo el texto es una sola sección
        return [{"title": "Documento completo", "content": markdown_text.strip()}]

    # Dividir el texto según las posiciones de los encabezados
    for i, match in enumerate(matches):
        current_title = f"{match.group(2).strip()}."
        current_level = len(match.group(1))

        # El final de la sección actual es el inicio del siguiente encabezado
        end_index = (
            matches[i + 1].start() if i + 1 < len(matches) else len(markdown_text)
        )

        # El contenido de la sección es el texto entre el final del encabezado
        # actual y el inicio del siguiente.
        content = markdown_text[match.end() : end_index].strip()

        sections.append(
            {
                "title": unmark(current_title),
                "content": unmark(content),
                "level": current_level,
            }
        )

    return sections


def markdown_for_tts(file_path: str) -> Optional[str]:
    """
    Convierte el contenido de un archivo a formato Markdown.
    Utiliza pandoc para la conversión de formatos complejos.
    """
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    try:
        if ext in [".txt", ".md"]:
            # Para archivos de texto o Markdown, simplemente los leemos
            with open(file_path, encoding="utf-8") as f:
                text = f.read()
        elif ext == ".pdf":
            text = []
            # --- Paso 1: Intentar extraer texto con PyMuPDF ---
            doc = fitz.open(file_path)
            for page_num in range(len(doc)):
                page = doc[page_num]
                page_text = page.get_text("text")  # type: ignore[attr-defined]

                if page_text.strip():  # Si hay texto, lo usamos
                    text.append(page_text)
                else:
                    # --- Paso 2: Si no hay texto, usamos OCR ---
                    logger.info(f"[INFO] Página {page_num} sin texto, aplicando OCR...")
                    images = convert_from_path(
                        file_path, first_page=page_num, last_page=page_num
                    )

                    for image in images:
                        ocr_text = pytesseract.image_to_string(
                            image, lang="spa"
                        )  # FIXME: Parametrizar otros idiomas
                        text.append(ocr_text)

            return "\n".join(text)
        elif ext == ".doc":
            # Para .doc, usamos antiword para convertir a DocBook,
            # y luego Pandoc convierte de DocBook a Markdown
            try:
                # 1. Convertir .doc a DocBook XML con antiword
                antiword_result = subprocess.run(
                    ["antiword", "-x", "db", file_path],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                intermediate_docbook = antiword_result.stdout

                # 2. Pasar el DocBook a Pandoc para convertirlo a Markdown
                pandoc_result = subprocess.run(
                    ["pandoc", "--from", "docbook", "--to", "markdown", "--wrap=none"],
                    input=intermediate_docbook,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                text = pandoc_result.stdout
            except FileNotFoundError:
                logger.error(
                    "`antiword` o `pandoc` no están instalados. Por favor, instálalos."
                )
                return None
        elif ext in PANDOC_EXTS:
            # Usar Pandoc para una conversión robusta
            # El argumento '--extract-media=.' extrae imágenes a una carpeta
            # '--wrap=none' evita el salto de línea en 80 columnas
            # '--to markdown' especifica el formato de salida
            result = subprocess.run(
                [
                    "pandoc",
                    file_path,
                    "--to",
                    "markdown",
                    "--extract-media=.",
                    "--wrap=none",
                ],
                capture_output=True,
                text=True,
                check=True,
                encoding="utf-8",
            )
            text = result.stdout
        else:
            logger.error(
                f"Tipo de archivo no soportado para conversión a Markdown: {os.path.basename(file_path)}"
            )
            return None

    except FileNotFoundError:
        logger.error(
            "Pandoc no está instalado. Por favor, instálalo para convertir archivos complejos."
        )
        return None
    except subprocess.CalledProcessError as e:
        logger.error(
            f"Error al procesar el archivo con Pandoc: {os.path.basename(file_path)} - {e.stderr}"
        )
        return None
    except Exception as e:
        logger.error(
            f"Error inesperado al procesar el archivo {os.path.basename(file_path)}: {e}"
        )
        return None

    return replace_roman_numerals_with_ordinals(text)
