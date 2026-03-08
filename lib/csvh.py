import logging
import asyncio
import pandas as pd  # Para manejar CSV

from collections.abc import Hashable

logger = logging.getLogger(__name__)


def empty_cell(value) -> bool:
    """Verifica si un campo está vacío o es None."""
    return (
        value is None
        or pd.isna(value)
        or (isinstance(value, str) and not value.strip())
    )


def response_text(response: str) -> str:
    """Extrae el texto de respuesta, removiendo las fuentes si existen."""
    return (
        response.split("Fuentes:")[0].strip()
        if "Fuentes:" in response
        else response.strip()
    )


class CSVManager:
    def __init__(self, query_fn=None):
        self.dataframe = None
        self._query_fn = query_fn

    async def _query(self, prompt: str) -> str:
        if self._query_fn is None:
            raise RuntimeError("CSVManager: necesita query_fn en el constructor.")
        result = self._query_fn(prompt)
        if asyncio.iscoroutine(result):
            return await result
        return result

    def cargar_csv(self, file_path: str) -> pd.DataFrame:
        """Carga un archivo CSV y devuelve un DataFrame."""
        if not file_path:
            return pd.DataFrame([{"Error": "No se proporcionó archivo CSV."}])

        try:
            self.dataframe = pd.read_csv(file_path)
            logger.info(f"CSV cargado desde: {file_path}. Filas: {len(self.dataframe)}")
            return self.dataframe
        except Exception as e:
            logger.error(f"Error cargando CSV: {e}", exc_info=True)
            return pd.DataFrame([{"Error": f"No se pudo cargar el CSV: {e}"}])

    def actualizar_csv(self, dataframe: pd.DataFrame) -> str:
        """Actualiza el DataFrame interno con los cambios de la tabla Gradio."""
        if dataframe is None:
            return "❌ No hay datos de CSV para actualizar."
        self.dataframe = dataframe
        logger.info(f"CSV actualizado en memoria. Filas: {len(self.dataframe)}")
        return "✅ CSV actualizado en memoria"

    def _ensure_csv_columns_exist(self):
        """Asegura que las columnas requeridas existan en el CSV."""
        if self.dataframe is None:
            return

        required_columns = ["Answer", "Advice", "Syllabus Area(s)"]
        for column in required_columns:
            if column not in self.dataframe.columns:
                self.dataframe[column] = None

    async def _fill_advice_field(self, row_index: Hashable, question: str) -> bool:
        """Rellena el campo 'Advice' para una fila específica."""
        if self.dataframe is None:
            return False

        try:
            advice_response = await self._query(
                f"Da un consejo o contexto para la pregunta de oposición: '{question}'"
            )
            advice_text = response_text(advice_response)
            self.dataframe.loc[row_index, "Advice"] = advice_text
            logger.debug(f"Advice rellenado para fila {row_index}.")
            return True
        except Exception as e:
            logger.error(
                "Error rellenando 'Advice' para fila "
                f"{row_index} ({question[:50]}...): {e}",
                exc_info=True,
            )
            self.dataframe.loc[row_index, "Advice"] = f"Error al rellenar: {e}"
            return False

    async def _fill_syllabus_field(self, row_index: Hashable, question: str) -> bool:
        """Rellena el campo 'Syllabus Area(s)' para una fila específica."""
        if self.dataframe is None:
            return False

        try:
            syllabus_response = await self._query(
                "¿A qué área del temario de oposiciones "
                f"pertenece esta pregunta?: '{question}'. Responde solo con el área."
            )
            syllabus_text = response_text(syllabus_response)
            self.dataframe.loc[row_index, "Syllabus Area(s)"] = syllabus_text
            logger.debug(f"Syllabus Area(s) rellenado para fila {row_index}.")
            return True
        except Exception as e:
            logger.error(
                "Error rellenando 'Syllabus Area(s)' "
                f"para fila {row_index} ({question[:50]}...): {e}",
                exc_info=True,
            )
            self.dataframe.loc[row_index, "Syllabus Area(s)"] = (
                f"Error al rellenar: {e}"
            )
            return False

    async def _process_csv_row(self, row_index: Hashable, row) -> int:
        """Procesa una fila individual del CSV y 
        retorna el número de actualizaciones."""
        question = row.get("Question", "")
        if not question:
            logger.warning(f"⚠️ Pregunta vacía en fila {row_index}. Saltando.")
            return 0

        updates = 0

        # Rellenar 'Advice' si está vacío
        advice_value = row.get("Advice")
        if empty_cell(advice_value):
            if await self._fill_advice_field(row_index, question):
                updates += 1

        # Rellenar 'Syllabus Area(s)' si está vacío
        syllabus_value = row.get("Syllabus Area(s)")
        if empty_cell(syllabus_value):
            if await self._fill_syllabus_field(row_index, question):
                updates += 1

        return updates

    def _save_enriched_csv(self, output_path: str, total_updates: int) -> str:
        """Guarda el CSV enriquecido si hay actualizaciones."""
        if self.dataframe is None:
            return "Error: No hay datos CSV para guardar."

        if total_updates > 0:
            try:
                self.dataframe.to_csv(output_path, index=False)
                logger.info(
                    f"CSV enriquecido guardado en: {output_path}. "
                    f"Total de actualizaciones: {total_updates}"
                )
                return output_path
            except Exception as e:
                logger.error(f"Error guardando CSV enriquecido: {e}", exc_info=True)
                return f"Error al guardar el CSV enriquecido: {e}"
        else:
            logger.info("No había campos vacíos para actualizar en el CSV.")
            return "No había campos para actualizar."

    async def rellenar_campos(self) -> str:
        """
        Rellena los campos 'Answer' y 'Advice' en el CSV usando el LLM si están vacíos.
        Devuelve la ruta al archivo CSV enriquecido.
        """
        if self.dataframe is None or len(self.dataframe) == 0:
            return "No hay datos CSV cargados para rellenar."

        output_path = "/tmp/enriched_questions.csv"
        self._ensure_csv_columns_exist()
        logger.info(f"Iniciando rellenado de {len(self.dataframe)} preguntas en CSV...")

        # Procesar todas las filas
        total_updates = 0
        for i, row in self.dataframe.iterrows():
            row_updates = await self._process_csv_row(i, row)
            total_updates += row_updates

        return self._save_enriched_csv(output_path, total_updates)
