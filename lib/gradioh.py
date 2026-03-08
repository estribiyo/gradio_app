# lib/gradioh.py
# Fachada: reexporta todo desde handlers/ para mantener compatibilidad con main.py

from .handlers.health import check_services_health
from .handlers.ollama import (
    listar_modelos_ollama,
    eliminar_modelo_ollama,
    cambiar_modelo_activo,
    streamed_model_download,
    on_change,
)
from .handlers.rag import (
    eliminar_coleccion,
    exportar_coleccion_json,
    inspeccionar_coleccion,
    lista_colecciones,
    load_docs_with_progress,
    new_collection,
    obtener_estadisticas_coleccion,
    responder_chat_rag,
)
from .handlers.migrations import ejecutar_migraciones, cargar_estado_migraciones
from .handlers.csv import cargar_csv
from .handlers.tts import read_and_download, transcribe_audio
from .handlers.pdf import (
    convertir_de_pdf_a_markdown,
    guardar_perfil_regex,
    cargar_perfil_regex,
    actualizar_y_cargar_perfil,
)
from .handlers.rag_configs import (
    listar_rag_configs,
    cargar_rag_config,
    guardar_rag_config,
    eliminar_rag_config,
    listar_usuarios,
    asignar_rag_a_usuario,
)
from .handlers.migrations import ejecutar_migraciones, cargar_estado_migraciones
from .handlers.langflow import cambiar_flow_activo, cargar_ajustes
from .handlers.comfyui import processar_imatge_comfy, listar_workflows_comfy

__all__ = [
    "actualizar_y_cargar_perfil",
    "asignar_rag_a_usuario",
    "cambiar_flow_activo",
    "cambiar_modelo_activo",
    "cargar_ajustes",
    "cargar_csv",
    "cargar_estado_migraciones",
    "cargar_perfil_regex",
    "cargar_rag_config",
    "check_services_health",
    "convertir_de_pdf_a_markdown",
    "ejecutar_migraciones",
    "eliminar_coleccion",
    "eliminar_modelo_ollama",
    "eliminar_rag_config",
    "exportar_coleccion_json",
    "guardar_perfil_regex",
    "guardar_rag_config",
    "inspeccionar_coleccion",
    "lista_colecciones",
    "listar_modelos_ollama",
    "listar_rag_configs",
    "listar_usuarios",
    "listar_workflows_comfy",
    "load_docs_with_progress",
    "new_collection",
    "obtener_estadisticas_coleccion",
    "on_change",
    "processar_imatge_comfy",
    "read_and_download",
    "responder_chat_rag",
    "streamed_model_download",
    "transcribe_audio",
]
