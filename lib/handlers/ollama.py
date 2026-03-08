import httpx
import json
import logging
import gradio as gr
from ..llm import LLM_API_BASE, set_model
from ..config import get_verify_ssl

logger = logging.getLogger(__name__)


def on_change(input_control):
    if input_control:
        return input_control
    else:
        return ""


def streamed_model_download(modelo):
    if not modelo:
        yield "Debes especificar un modelo para descargar."
        return

    url = f"{LLM_API_BASE}/api/pull"
    try:
        msg = f"Iniciando la descarga del modelo: '{modelo}' ({url})..."
        logger.info(msg)
        with httpx.stream("POST", url, json={"name": modelo}, timeout=5) as response:
            if response.status_code != 200:
                error_message = "Error al descargar el modelo. " \
                                f"Código de estado: {response.status_code}"
                try:
                    error_details = f"{error_message}\nDetalles: {response.text}"
                    logger.error(error_details)
                    yield error_details
                except httpx.ReadTimeout:
                    logger.error(error_message)
                    yield f"{error_message}\nNo se pudieron obtener más detalles."
                return
            else:
                yield progreso(response)
                yield f"\nModelo '{modelo}' descargado correctamente."
    except httpx.ReadTimeout:
        yield "Error de tiempo de espera: La conexión con " \
              "Ollama se cerró inesperadamente. Inténtalo de nuevo más tarde."
    except httpx.HTTPError as e:
        yield f"Ocurrió un error HTTP inesperado: {str(e)}"


def progreso(response):
    completed_mb = 0
    progress_percent = 0.01
    for line in response.iter_lines():
        if line:
            try:
                logger.info(f"Recibido: {line}")
                data = json.loads(line)
                if "status" in data:
                    if data.get("digest") and data.get("total", 0) > 0:
                        total_mb = data["total"] / (1024 * 1024)
                        if "completed" in data:
                            completed_mb = data["completed"] / (1024 * 1024)
                            progress_percent = (data["completed"] / data["total"]) * 100
                        yield (
                            f"{data['status']}: {completed_mb:.2f} MB "
                            f"de {total_mb:.2f} MB ({progress_percent:.2f}%)"
                        )
                    else:
                        yield f"Estado: {data['status']}"
            except json.JSONDecodeError:
                logger.error(f"Recibido: {line}")
                yield f"Error: Se recibió una línea no JSON: {line}"


async def listar_modelos_ollama():
    """Obtiene la lista de modelos instalados en Ollama."""
    import httpx
    from ..llm import LLM_API_BASE, get_model

    try:
        async with httpx.AsyncClient(timeout=10, verify=get_verify_ssl()) as client:
            r = await client.get(f"{LLM_API_BASE}/api/tags")
        r.raise_for_status()
        modelos = r.json().get("models", [])
        if not modelos:
            return [], "No hay modelos instalados.", gr.update(choices=[], value=None)

        filas = [
            [
                m["name"],
                f"{m['size'] / 1024**3:.1f} GB",
                m.get("details", {}).get("parameter_size", "—"),
                m.get("details", {}).get("quantization_level", "—"),
            ]
            for m in modelos
        ]
        nombres = [m["name"] for m in modelos]
        return (
            filas, 
            f"✅ {len(modelos)} modelos encontrados.", 
            gr.update(choices=nombres, value=get_model())
        )
    except Exception as e:
        return (
            [], 
            f"❌ Error conectando con Ollama: {e}", 
            gr.update(choices=[], value=None)
        )


async def eliminar_modelo_ollama(nombre_modelo):
    if not nombre_modelo:
        return "⚠️ Selecciona un modelo para eliminar.", [], gr.update()

    try:
        async with httpx.AsyncClient(timeout=30, verify=get_verify_ssl()) as client:
            r = await client.request(
                "DELETE",
                f"{LLM_API_BASE}/api/delete",
                json={"name": nombre_modelo},
            )
        r.raise_for_status()
        gr.Info(f"Modelo '{nombre_modelo}' eliminado correctamente.")
        filas, msg, dropdown = await listar_modelos_ollama()
        return f"✅ Modelo '{nombre_modelo}' eliminado.", filas, dropdown
    except Exception as e:
        return f"❌ Error eliminando '{nombre_modelo}': {e}", [], gr.update()


async def cambiar_modelo_activo(nombre_modelo: str):
    """Cambia el modelo LLM activo sin reiniciar."""
    if not nombre_modelo:
        return "⚠️ Selecciona un modelo primero."

    set_model(nombre_modelo)
    gr.Info(f"Modelo activo cambiado a '{nombre_modelo}'.")
    return f"✅ Modelo activo: {nombre_modelo}"
