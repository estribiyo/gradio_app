import csv
import logging
import gradio as gr
from ..examenes import auth, import_questions_from_csv
from ..config import TESTS_API_EMAIL, TESTS_API_PASSWORD

logger = logging.getLogger(__name__)


async def cargar_csv(file_path):
    """
    Carga el CSV de forma robusta. Muestra el estado con gr.Info/gr.Error
    y devuelve SOLAMENTE la lista de listas para gr.Dataframe.
    """
    token = await auth(TESTS_API_EMAIL, TESTS_API_PASSWORD)
    if await import_questions_from_csv(file_path, token):
        gr.Info("Tests cargados en el backend de tests.")

    datos = []

    if not file_path or not file_path.name:
        gr.Error("Debe seleccionar un archivo CSV.")
        return []

    try:
        with open(file_path.name, "r", newline="", encoding="utf-8") as csvfile:
            reader = csv.reader(
                csvfile, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL
            )

            try:
                next(reader)
            except StopIteration:
                gr.Warning("Archivo CSV cargado, pero parece estar vacío.")
                return []

            for fila in reader:
                if len(fila) == 7 and any(item.strip() for item in fila):
                    datos.append(fila)

        gr.Info(f"Archivo cargado exitosamente: {len(datos)} preguntas.")

    except Exception as e:
        gr.Error(
            "Error fatal al leer el archivo. "
            f"Verifique el formato o la codificación: {e}"
        )
        return []

    return datos
