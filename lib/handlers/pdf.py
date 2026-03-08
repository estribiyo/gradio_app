import logging
import os
import gradio as gr
from ..config import CONFIG_DIR, RUNTIME_DIR
from ..md import clean_markdown_from_pdf, get_regex_profiles

logger = logging.getLogger(__name__)


def actualizar_y_cargar_perfil(nombre_perfil):
    return nombre_perfil, *cargar_perfil_regex(nombre_perfil)


def convertir_de_pdf_a_markdown(input_pdf, input_perfil_regex):
    fn = os.path.join(RUNTIME_DIR, "output.md")
    with open(fn, "w", encoding="utf-8") as tmp:
        try:
            output = clean_markdown_from_pdf(input_pdf, input_perfil_regex)
            tmp.write(output)
            tmp.flush()
            return (
                "Conversión y limpieza completadas con éxito",
                fn,
                output,
            )
        except Exception as e:
            return e, None, None


def guardar_perfil_regex(perfil_nombre, reglas_regex):
    """Guarda un nuevo perfil de regex en un archivo."""
    try:
        with open(os.path.join(CONFIG_DIR, f"{perfil_nombre}.regex"), "w") as f:
            f.write(reglas_regex)

        new_choices = get_regex_profiles()
        return f"Perfil '{perfil_nombre}' guardado con éxito.", gr.update(
            choices=new_choices
        )
    except Exception as e:
        return f"Error al guardar el perfil: {e}", gr.update(
            choices=get_regex_profiles()
        )


def cargar_perfil_regex(perfil_nombre):
    """Carga las reglas de un perfil de regex existente."""
    try:
        with open(os.path.join(CONFIG_DIR, f"{perfil_nombre}.regex"), "r") as f:
            rules_str = f.read()
            return rules_str, f"Perfil '{perfil_nombre}' cargado con éxito."
    except FileNotFoundError:
        return "", f"Error: Perfil '{perfil_nombre}' no encontrado."
    except Exception as e:
        return "", f"Error al cargar el perfil: {e}"
