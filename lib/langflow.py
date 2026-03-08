import json
import logging
import os

import requests

from .config import (
    API_KEY_STORAGE_PATH,
    LANGFLOW_API_URL,
    LANGFLOW_FLOW_ID,
    get_verify_ssl
)

logger = logging.getLogger(__name__)


def load_api_key_from_storage():
    """Carga la clave API desde el almacenamiento local (archivo o base de datos)."""
    if os.path.exists(API_KEY_STORAGE_PATH):
        with open(API_KEY_STORAGE_PATH) as file:
            return file.read().strip()
    return None


def save_api_key_to_storage(new_key):
    """Guarda la nueva clave API en el almacenamiento local."""
    with open(API_KEY_STORAGE_PATH, "w") as file:
        file.write(new_key)


def get_or_create_api_key():
    """Obtiene o crea una nueva clave API para el bot."""
    stored_api_key = load_api_key_from_storage()

    # Si ya existe una clave almacenada, la usamos
    if stored_api_key:
        return stored_api_key

    # Si no, procedemos a consultar la API de Langflow para ver si hay claves existentes
    url = f"{LANGFLOW_API_URL}/api/v1/api_key/"
    payload = json.dumps({"name": "TelegramBot", "is_active": True})
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    try:
        # Hacer una solicitud GET para obtener las claves API
        response = requests.get(url, headers=headers, data=payload)

        if response.status_code == 200:
            res = response.json()
            api_keys = res.get("api_keys", [])

            # Buscar coincidencia con la clave almacenada
            for key_data in api_keys:
                if stored_api_key and key_data["api_key"].startswith(
                    stored_api_key[:8]
                ):
                    logger.info("Clave encontrada. Usando la almacenada.")
                    return stored_api_key

            # Si no encontramos una coincidencia, crear una nueva
            logger.info("No se encontró coincidencia, creando nueva clave...")
            post_response = requests.post(url, headers=headers, data=payload)
            if post_response.status_code == 200:
                new_key = post_response.json().get("api_key")
                if new_key:
                    save_api_key_to_storage(new_key)
                    logger.info("Nueva clave generada y guardada en el almacenamiento.")
                    return new_key
                else:
                    raise Exception("No se recibió 'api_key' en la respuesta del POST.")
            else:
                raise Exception(
                    f"Error al crear nueva clave. Status: {post_response.status_code}"
                )
        else:
            raise Exception(f"Error al obtener claves. Status: {response.status_code}")
    except Exception as e:
        logger.error(f"Error en conexión: {e}")


async def query(session: str, question: str):
    import httpx

    url = f"{LANGFLOW_API_URL}/api/v1/run/{LANGFLOW_FLOW_ID}"
    payload = {
        "input_type": "chat",
        "output_type": "chat",
        "input_value": question,
        "session_id": session,
    }
    headers = {
        "Content-Type": "application/json",
        "x-api-key": LANGFLOW_API_KEY,
    }
    try:
        async with httpx.AsyncClient(timeout=60, verify=get_verify_ssl()) as client:
            response = await client.post(url, json=payload, headers=headers)
        logger.info(f"Petición a: {url}")
        response.raise_for_status()

        try:
            res = response.json()
        except Exception as e:
            logger.error(f"Error decodificando JSON de Langflow: {e}")
            return f"Error decodificando la respuesta de Langflow: {e}"

        return res["outputs"][0]["outputs"][0]["results"]["message"]["text"]

    except httpx.HTTPStatusError as e:
        logger.error(f"Error HTTP al llamar a Langflow: {e}")
        return f"Error de la API de Langflow (HTTP Error): {e}"
    except httpx.RequestError as e:
        logger.error(f"Error de red/petición: {e}")
        return f"Error de red al conectar con Langflow: {url}"
    except (KeyError, TypeError) as e:
        logger.error(f"Estructura de respuesta inesperada: {e}")
        return "Error interno: la estructura de la respuesta de Langflow es incorrecta."

async def listar_flows():
    """Obtiene la lista de flows disponibles en Langflow."""
    import httpx

    try:
        async with httpx.AsyncClient(timeout=10, verify=get_verify_ssl()) as client:
            r = await client.get(
                f"{LANGFLOW_API_URL}/api/v1/flows/",
                headers={"x-api-key": LANGFLOW_API_KEY},
            )
        r.raise_for_status()
        flows = r.json()
        if not flows:
            return [], "No hay flows disponibles."

        filas = [
            [
                f["id"],
                f["name"],
                f.get("description", "—"),
                "✅ Activo" if f["id"] == LANGFLOW_FLOW_ID else "",
            ]
            for f in flows
        ]
        return filas, f"✅ {len(flows)} flows encontrados."
    except Exception as e:
        return [], f"❌ Error conectando con Langflow: {e}"


def set_flow(flow_id: str):
    """Cambia el flow activo en tiempo de ejecución."""
    global LANGFLOW_FLOW_ID
    LANGFLOW_FLOW_ID = flow_id

LANGFLOW_API_KEY = get_or_create_api_key()
