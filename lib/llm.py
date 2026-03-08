import os
import re

LLM_API_BASE = os.getenv("LLM_API_BASE", "http://ollama:11434")
LLM_EMBEDDING_MODEL_NAME = os.getenv("LLM_EMBEDDING_MODEL_NAME", "mxbai-embed-large")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "llama3:8b")

def set_model(nombre: str):
    """Cambia el modelo activo en tiempo de ejecución."""
    global LLM_MODEL_NAME
    LLM_MODEL_NAME = nombre


def get_model() -> str:
    return LLM_MODEL_NAME

# --- Función auxiliar para procesar la respuesta del LLM y enviarla a Telegram ---
async def parse_llm_response(api_response_data: str) -> dict:
    """
    Parsea la respuesta raw del LLM utilizando expresiones regulares.
    """
    pattern = r"(?:<think>(.*?)</think>)?\s*(.*?)\s*(?:Fuentes:\s*(.+))?$"
    matches = re.search(pattern, api_response_data, flags=re.DOTALL)
    if matches:
        return {
            "think_block_content": matches.group(1).strip()
            if matches.group(1)
            else None,
            "main_answer_body": matches.group(2).strip() if matches.group(2) else None,
            "references_content": matches.group(3).strip()
            if matches.group(3)
            else None,
        }
    else:
        return {
            "think_block_content": None,
            "main_answer_body": None,
            "references_content": None,
        }