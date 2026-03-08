import asyncio
import io
import json
import logging
import os

import gradio as gr
import httpx
from PIL import Image
from ..config import COMFYUI_API_URL, get_verify_ssl
from pathlib import Path

logger = logging.getLogger(__name__)


def listar_workflows_comfy():
    """Lista los archivos JSON de workflows disponibles en data/config/comfyui/"""
    workflow_dir = Path("data/config/comfyui")
    if not workflow_dir.exists():
        return []

    workflows = []
    for f in workflow_dir.glob("*.json"):
        workflows.append(f.stem)
    return workflows


def parse_workflow_nodes(workflow: dict):
    """
    Detecta automáticamente nodos de entrada (LoadImage) y salida (SaveImage).
    Soporta:
    - Formato UI: workflow["nodes"] es un array
    - Formato API con wrapper: workflow["prompt"] es el dict
    - Formato API directo: el dict contiene los nodos directamente
    Devuelve: (input_node_id, output_node_id)
    """
    input_node_id = None
    output_node_id = None

    # Determinar dónde están los nodos
    prompt = None
    if "nodes" in workflow:
        # Formato UI
        prompt = workflow.get("nodes", [])
    elif "prompt" in workflow and isinstance(workflow["prompt"], dict):
        # Formato API con wrapper {"prompt": {...}}
        prompt = workflow.get("prompt", {})
    else:
        # Formato API directo (el dict es el prompt)
        prompt = workflow

    # Buscar nodos
    if isinstance(prompt, list):
        # Formato UI
        for node in prompt:
            node_type = node.get("type", "")
            node_id = str(node.get("id", ""))

            if node_type == "LoadImage":
                input_node_id = node_id
                logger.info(f"Input node detected: {node_id} (LoadImage)")
            elif node_type == "SaveImage":
                output_node_id = node_id
                logger.info(f"Output node detected: {node_id} (SaveImage)")
    elif isinstance(prompt, dict):
        # Formato API
        for node_id, node_data in prompt.items():
            node_type = node_data.get("class_type", "")

            if node_type == "LoadImage":
                input_node_id = node_id
                logger.info(f"Input node detected: {node_id} (LoadImage)")
            elif node_type == "SaveImage":
                output_node_id = node_id
                logger.info(f"Output node detected: {node_id} (SaveImage)")

    # Fallback: buscar cualquier nodo con imágenes
    if not output_node_id:
        if "nodes" in workflow:
            for node in workflow.get("nodes", []):
                if node.get("type") in ["PreviewImage", "SaveImage"]:
                    output_node_id = str(node.get("id", ""))
                    break
        elif "prompt" in workflow:
            for node_id in workflow.get("prompt", {}):
                if workflow["prompt"][node_id].get("class_type") in \
                    ["PreviewImage", "SaveImage"]:
                    output_node_id = node_id
                    break

    return input_node_id, output_node_id


def set_input_image(workflow: dict, image_filename: str) -> dict:
    """
    Actualiza el nodo de entrada con la imagen.
    Soporta formato UI, API con wrapper y API directo.
    """
    workflow_copy = json.loads(json.dumps(workflow))

    # Determinar dónde están los nodos
    prompt = None
    if "nodes" in workflow_copy:
        # Formato UI
        prompt = workflow_copy.get("nodes", [])
    elif "prompt" in workflow_copy and isinstance(workflow_copy.get("prompt"), dict):
        # Formato API con wrapper {"prompt": {...}}
        prompt = workflow_copy.get("prompt", {})
    else:
        # Formato API directo
        prompt = workflow_copy

    if isinstance(prompt, list):
        # Formato UI
        for node in prompt:
            if node.get("type") == "LoadImage":
                if "inputs" in node:
                    node["inputs"]["image"] = image_filename
                    logger.info(f"Set input image in UI node: {node.get('id')}")
    elif isinstance(prompt, dict):
        # Formato API
        for node_id, node_data in prompt.items():
            if node_data.get("class_type") == "LoadImage":
                if "inputs" in node_data:
                    node_data["inputs"]["image"] = image_filename
                    logger.info(f"Set input image in API node: {node_id}")

    return workflow_copy


async def get_comfyui_history(prompt_id: str, timeout: int = 120):
    """Obtiene el historial de ejecución de un prompt."""
    async with httpx.AsyncClient(timeout=timeout, verify=get_verify_ssl()) as client:
        for _ in range(timeout):
            try:
                r = await client.get(f"{COMFYUI_API_URL}/api/history/{prompt_id}")
                if r.status_code == 200:
                    data = r.json()
                    if prompt_id in \
                            data and \
                            data[prompt_id].get("status", {}).get("completed", False):
                        return data[prompt_id]
            except Exception as e:
                logger.warning(f"Error checking history: {e}")
            await asyncio.sleep(1)
    return None


async def upload_image_to_comfy(image_path: str) -> str:
    """Sube una imagen a ComfyUI y devuelve el nombre del archivo."""
    async with httpx.AsyncClient(timeout=60, verify=get_verify_ssl()) as client:
        with open(image_path, "rb") as f:
            files = {"image": (os.path.basename(image_path), f, "image/png")}
            r = await client.post(f"{COMFYUI_API_URL}/upload/image", files=files)
        if r.status_code == 200:
            data = r.json()
            return data.get("name", "")
        raise Exception(f"Error uploading image: {r.text}")


async def queue_prompt(workflow: dict):
    """Envía un workflow a ComfyUI para procesar."""
    prompt_json = {"prompt": workflow, "client_id": ""}

    async with httpx.AsyncClient(timeout=30, verify=get_verify_ssl()) as client:
        r = await client.post(f"{COMFYUI_API_URL}/prompt", json=prompt_json)
        if r.status_code == 200:
            data = r.json()
            return data.get("prompt_id", "")
        raise Exception(f"Error queueing prompt: {r.text}")


async def get_output_images(history: dict) -> list:
    """Extrae las imágenes de salida del historial de ComfyUI."""
    images = []

    if not history or "outputs" not in history:
        return images

    for node_id, node_data in history.get("outputs", {}).items():
        if "images" in node_data:
            for img in node_data["images"]:
                images.append({
                    "filename": img.get("filename"),
                    "type": img.get("type", "output"),
                    "subfolder": img.get("subfolder", ""),
                })
    return images


async def download_image(
    filename: str, 
    subfolder: str = "", 
    folder_type: str = "output"
) -> bytes:
    """Descarga una imagen de ComfyUI."""
    params = {
        "filename": filename,
        "subfolder": subfolder,
        "type": folder_type,
    }
    async with httpx.AsyncClient(timeout=60, verify=get_verify_ssl()) as client:
        r = await client.get(f"{COMFYUI_API_URL}/view", params=params)
        if r.status_code == 200:
            return r.content
        raise Exception(f"Error downloading image: {r.status_code}")


async def processar_imatge_comfy(
    imagen_input,
    workflow_seleccionado: str,
    progress=gr.Progress(track_tqdm=True),
):
    """
    Procesa una imagen con ComfyUI usando el workflow seleccionado.
    Detecta automáticamente los nodos de entrada y salida.
    """
    if not imagen_input or not workflow_seleccionado:
        return None, "⚠️ Selecciona una imagen y un workflow."

    try:
        image_path = imagen_input.name if \
            hasattr(imagen_input, 'name') else imagen_input

        progress(0.1, desc="Analizando workflow...")
        workflow_path = f"data/config/comfyui/{workflow_seleccionado}.json"
        if not os.path.exists(workflow_path):
            return None, f"❌ Workflow no encontrado: {workflow_seleccionado}"

        with open(workflow_path, "r") as f:
            workflow = json.load(f)

        input_node, output_node = parse_workflow_nodes(workflow)
        if not input_node:
            return None, "❌ No se detectó nodo LoadImage en el workflow"
        if not output_node:
            return None, "❌ No se detectó nodo SaveImage en el workflow"

        logger.info(f"Workflow: input={input_node}, output={output_node}")

        progress(0.2, desc="Subiendo imagen a ComfyUI...")
        image_filename = await upload_image_to_comfy(image_path)

        progress(0.3, desc="Configurando workflow...")
        workflow = set_input_image(workflow, image_filename)

        progress(0.4, desc="Enviando a ComfyUI...")
        prompt_id = await queue_prompt(workflow)
        if not prompt_id:
            return None, "❌ Error al enviar el prompt a ComfyUI"

        progress(0.6, desc="Procesando imagen...", total=1.0)

        history = await get_comfyui_history(prompt_id, timeout=300)
        if not history:
            return None, "❌ Timeout esperando el procesamiento"

        progress(0.8, desc="Descargando resultado...")
        output_images = await get_output_images(history)

        if not output_images:
            return None, "❌ No se generaron imágenes"

        for img_info in output_images:
            img_bytes = await download_image(
                img_info["filename"],
                img_info.get("subfolder", ""),
                img_info.get("type", "output"),
            )
            img_pil = Image.open(io.BytesIO(img_bytes))
            return img_pil, "✅ Imagen procesada correctamente"

        return None, "❌ Error al procesar la imagen"

    except Exception as e:
        logger.error(f"Error processing image with ComfyUI: {e}", exc_info=True)
        return None, f"❌ Error: {str(e)}"
