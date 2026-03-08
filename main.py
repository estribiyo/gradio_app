#!/usr/bin/env python
# /app/main.py

import logging
import threading
import asyncio
import gradio as gr
import uvicorn
from lib.db import run_migrations

from lib import config
from lib.config import (
    GRADIO_SERVER_NAME,
    GRADIO_SERVER_PORT,
    TTS_VOICE,
    projects,
    set_verify_ssl,
)
from lib.fastapi import fastapi_app
from lib.files import FILE_LOADERS
from lib.gradioh import (
    actualizar_y_cargar_perfil,
    asignar_rag_a_usuario,
    cambiar_flow_activo,
    cargar_ajustes,
    cargar_csv,
    cargar_rag_config,
    check_services_health,
    convertir_de_pdf_a_markdown,
    eliminar_coleccion,
    eliminar_modelo_ollama,
    eliminar_rag_config,
    exportar_coleccion_json,
    guardar_perfil_regex,
    guardar_rag_config,
    lista_colecciones,
    listar_modelos_ollama,
    listar_rag_configs,
    listar_usuarios,
    listar_workflows_comfy,
    load_docs_with_progress,
    obtener_estadisticas_coleccion,
    on_change,
    processar_imatge_comfy,
    read_and_download,
    responder_chat_rag,
    streamed_model_download,
    transcribe_audio,
    ejecutar_migraciones,
    cargar_estado_migraciones,
)
from lib.llm import LLM_API_BASE
from lib.md import get_regex_profiles
from lib.qdrant import feed_rag
from lib.csvh import CSVManager
from lib.langflow import query as langflow_query

logger = logging.getLogger(__name__)

perfiles = get_regex_profiles()

csv_manager = CSVManager(query_fn=lambda q: langflow_query("csv", q))

# Ejecutar migraciones antes de arrancar la UI
logger.info("Ejecutando migraciones pendientes...")
asyncio.run(run_migrations())
logger.info("Migraciones completadas.")

# --- Definición del Bloque de Gradio (iface) ---
with gr.Blocks() as iface:
    with gr.Tab("🖥️ Estado del sistema"):
        estado_output = gr.Textbox(
            label="Servicios",
            interactive=False,
            lines=8,
        )
        refresh_btn = gr.Button("🔄 Actualizar")
        refresh_btn.click(
            fn=check_services_health,
            inputs=[],
            outputs=[estado_output],
        )
        iface.load(
            fn=check_services_health,
            inputs=[],
            outputs=[estado_output],
        )

    with gr.Tab("👂 Transcripción de audio (STT)"):
        with gr.Row():
            with gr.Column(scale=1):
                audio_input = gr.File(
                    label="Sube tu archivo de audio", file_types=["audio"]
                )
                transcribe_btn = gr.Button("Transcribir audio")

            with gr.Column(scale=3):
                transcription_output = gr.Textbox(
                    label="Transcripción", interactive=False, lines=10
                )
                transcribe_btn.click(
                    fn=transcribe_audio,
                    inputs=audio_input,
                    outputs=transcription_output,
                )

    with gr.Tab("📢 Leer documento (TTS)"):
        with gr.Row():
            with gr.Column(scale=1):
                tts_model = gr.Dropdown(
                    label="Voz",
                    choices=[TTS_VOICE],
                    interactive=True,
                )
                speech_input = gr.File(
                    label="Sube tu archivo para leer",
                    file_types=list(FILE_LOADERS),
                    file_count="single",
                )
                read_btn = gr.Button("Leer documento")

            with gr.Column(scale=3):
                gr.Markdown("## Audios")
                output_html = gr.HTML(label="Audios generados")
                download_btn = gr.File(label="Descargar audios (ZIP)")
                read_btn.click(
                    fn=read_and_download,
                    inputs=[speech_input, tts_model],
                    outputs=[output_html, download_btn],
                )

    with gr.Tab("🖼️ ComfyUI"):
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### Configuración")
                workflow_dropdown = gr.Dropdown(
                    label="Workflow JSON",
                    choices=listar_workflows_comfy(),
                    interactive=True,
                )
                refresh_workflows_btn = gr.Button("🔄 Actualizar workflows")

                def actualizar_workflows():
                    return gr.update(choices=listar_workflows_comfy())

                refresh_workflows_btn.click(
                    fn=actualizar_workflows,
                    inputs=[],
                    outputs=[workflow_dropdown],
                )

            with gr.Column(scale=1):
                gr.Markdown("### Imagen de entrada")
                imagen_input = gr.Image(
                    label="Sube una imagen",
                    sources=["upload"],
                    type="filepath",
                )
                procesar_btn = gr.Button("🎨 Procesar imagen")

            with gr.Column(scale=2):
                gr.Markdown("### Resultado")
                imagen_output = gr.Image(
                    label="Imagen procesada",
                    type="pil",
                )
                status_output = gr.Textbox(
                    label="Estado",
                    interactive=False,
                )

            procesar_btn.click(
                fn=processar_imatge_comfy,
                inputs=[imagen_input, workflow_dropdown],
                outputs=[imagen_output, status_output],
            )

    with gr.Tab("💬 RAG") as rag_tab:
        with gr.Tab("💬 Chat"):
            with gr.Row():
                rag_config_selector = gr.Dropdown(
                    label="Configuración RAG",
                    choices=[],
                    interactive=True,
                )
                btn_recargar_chat_configs = gr.Button("🔄", scale=0)

            rag_config_state = gr.State(None)
            chatbot = gr.Chatbot(label="Chat")
            msg = gr.Textbox(label="Mensaje", placeholder="Escribe tu pregunta...")
            enviar_btn = gr.Button("Enviar", variant="primary")
            chat_history_state = gr.State([])

            async def cargar_configs_chat():
                filas, _ = await listar_rag_configs()
                nombres = [f[1] for f in filas]
                return gr.update(choices=nombres, value=nombres[0] if nombres else None)

            async def seleccionar_config_chat(nombre):
                if not nombre:
                    return None
                filas, _ = await listar_rag_configs()
                fila = next((f for f in filas if f[1] == nombre), None)
                if not fila:
                    return None
                rag_id = fila[0]
                name, collection, prompt, llm, emb, _ = await cargar_rag_config(rag_id)
                return {
                    "name": name,
                    "qdrant_collection": collection,
                    "system_prompt": prompt,
                    "llm_model": llm,
                    "embedding_model": emb,
                }

            rag_tab.select(
                fn=cargar_configs_chat, inputs=[], outputs=[rag_config_selector]
            )
            btn_recargar_chat_configs.click(
                fn=cargar_configs_chat, inputs=[], outputs=[rag_config_selector]
            )
            rag_config_selector.change(
                fn=seleccionar_config_chat,
                inputs=[rag_config_selector],
                outputs=[rag_config_state],
            )
            enviar_btn.click(
                fn=responder_chat_rag,
                inputs=[msg, chat_history_state, rag_config_state],
                outputs=[chatbot, msg, chat_history_state],
            )
            msg.submit(
                fn=responder_chat_rag,
                inputs=[msg, chat_history_state, rag_config_state],
                outputs=[chatbot, msg, chat_history_state],
            )

        with gr.Tab("📂 Documentos") as docs_tab:
            with gr.Row():
                output_message = gr.Textbox(label="Estado", value="Esperando...")

            with gr.Row():
                with gr.Column(scale=6):
                    origen_documentos = gr.Text(
                        label="Ruta documentos",
                        value=[p for p in projects][0] if projects else "default",
                        interactive=True,
                    )
                with gr.Column(scale=5):
                    listado_colecciones = gr.Dropdown(
                        label="Colecciones",
                        choices=[],
                        interactive=True,
                        allow_custom_value=True,
                    )
                with gr.Row(scale=1):
                    with gr.Column():
                        btn_escanear_docs = gr.Button(value="🔍")
                    with gr.Column():
                        btn_eliminar_coleccion = gr.Button(
                            value="🗑", variant="stop", size="sm"
                        )

            with gr.Row():
                estadisticas_output = gr.Textbox(
                    label="Estadísticas",
                    interactive=False,
                    lines=8,
                )

            with gr.Row():
                exportar_btn = gr.Button("💾 Exportar colección a JSON")
                estado_exportacion = gr.Textbox(
                    label="Estado de exportación", interactive=False
                )
                archivo_exportado = gr.File(
                    label="Descargar archivo exportado", interactive=False
                )

            exportar_btn.click(
                fn=exportar_coleccion_json,
                inputs=[listado_colecciones],
                outputs=[estado_exportacion, archivo_exportado],
            )
            listado_colecciones.change(
                fn=obtener_estadisticas_coleccion,
                inputs=[listado_colecciones],
                outputs=[estadisticas_output],
            )
            btn_eliminar_coleccion.click(
                eliminar_coleccion,
                inputs=[listado_colecciones],
                outputs=[output_message],
            )
            btn_escanear_docs.click(
                load_docs_with_progress,
                inputs=[origen_documentos, listado_colecciones],
                outputs=output_message,
                show_progress="full",
            )
            docs_tab.select(
                fn=lista_colecciones,
                inputs=[],
                outputs=[listado_colecciones],
            )

    with gr.Tab("🗃 CSV"):
        with gr.Row():
            with gr.Column(scale=1):
                csv_file = gr.File(label="Carga de preguntas", file_types=[".csv"])
                cargar_csv_btn = gr.Button("Cargar CSV")
                actualizar_estado = gr.Textbox(label="Status", interactive=False)
                enriquecer_btn = gr.Button("Fill empty fields in CSV")
                archivo_enriquecido = gr.File(label="Download enriched CSV")
                enriquecer_btn.click(
                    fn=lambda: asyncio.run(csv_manager.rellenar_campos()),
                    inputs=[],
                    outputs=[actualizar_estado, archivo_enriquecido],
                )

            with gr.Column(scale=3):
                tabla = gr.Dataframe(
                    headers=[
                        "Question",
                        "Syllabus Area(s)",
                        "Advice",
                        "Correct Answer",
                        "Wrong Answer 1",
                        "Wrong Answer 2",
                        "Wrong Answer 3",
                    ],
                    interactive=True,
                    wrap=False,
                )

            cargar_csv_btn.click(
                fn=cargar_csv,
                inputs=[csv_file],
                outputs=[tabla],
            )

    with gr.Tab("✍️ PDF a Markdown"):
        with gr.Row():
            with gr.Column(scale=1):
                listado_perfiles_regex = gr.Dropdown(
                    label="Perfiles disponibles",
                    choices=perfiles,
                    interactive=True,
                )
                perfiles_regex = gr.Textbox(
                    label="Perfil de regex",
                    value=listado_perfiles_regex.value,
                    interactive=True,
                )
                reglas_regex = gr.Textbox(
                    label="Reglas",
                    lines=10,
                    interactive=True,
                )
                guardar_perfil_btn = gr.Button("Guardar Perfil")

            with gr.Column(scale=1):
                pdf_file = gr.File(label="Subir PDF")
                estado_conversion = gr.Textbox(label="Status", interactive=False)
                convertir_btn = gr.Button("Convertir a Markdown")

            with gr.Column(scale=4):
                convertido = gr.Textbox(
                    label="Previsualización",
                    lines=20,
                    interactive=True,
                )
                archivo_markdown = gr.File(label="Descargar archivo")

            convertir_btn.click(
                fn=convertir_de_pdf_a_markdown,
                inputs=[pdf_file, perfiles_regex],
                outputs=[estado_conversion, archivo_markdown, convertido],
            )
            guardar_perfil_btn.click(
                fn=guardar_perfil_regex,
                inputs=[perfiles_regex, reglas_regex],
                outputs=[estado_conversion, listado_perfiles_regex],
            )
            listado_perfiles_regex.change(
                fn=actualizar_y_cargar_perfil,
                inputs=[listado_perfiles_regex],
                outputs=[perfiles_regex, reglas_regex, estado_conversion],
            )

    with gr.Tab("🧠 RAG Configs") as rag_configs_tab:

        rag_id_state = gr.State(None)

        with gr.Row():
            with gr.Column(scale=2):
                gr.Markdown("### Configuraciones")
                tabla_rag_configs = gr.Dataframe(
                    headers=["ID", "Nombre", "Colección", "Modelo LLM", "Embeddings"],
                    interactive=False,
                    wrap=False,
                )
                estado_rag_lista = gr.Textbox(label="Estado", interactive=False)
                with gr.Row():
                    btn_nueva_config = gr.Button("➕ Nueva")
                    btn_recargar_configs = gr.Button("🔄 Recargar")
                    btn_eliminar_config = gr.Button(
                        "🗑 Eliminar seleccionada", variant="stop"
                    )

            with gr.Column(scale=3):
                gr.Markdown("### Editor")
                rag_nombre = gr.Textbox(
                    label="Nombre / ID", placeholder="oposiciones_ana"
                )
                rag_collection = gr.Dropdown(
                    label="Colección Qdrant",
                    choices=[],
                    allow_custom_value=True,
                    interactive=True,
                )
                rag_llm_model = gr.Dropdown(
                    label="Modelo LLM",
                    choices=[],
                    allow_custom_value=True,
                    interactive=True,
                )
                rag_embedding_model = gr.Dropdown(
                    label="Modelo Embeddings",
                    choices=["nomic-embed-text:latest", "mxbai-embed-large:latest"],
                    allow_custom_value=True,
                    interactive=True,
                )
                rag_system_prompt = gr.Textbox(
                    label="System Prompt",
                    lines=10,
                    placeholder="Eres un asistente experto en...",
                    interactive=True,
                )
                with gr.Row():
                    btn_guardar_config = gr.Button("💾 Guardar", variant="primary")
                    btn_limpiar_editor = gr.Button("🧹 Limpiar")
                estado_rag_editor = gr.Textbox(label="Estado", interactive=False)

        gr.Markdown("---")
        gr.Markdown("### Asignación de usuarios")
        with gr.Row():
            with gr.Column(scale=2):
                tabla_usuarios = gr.Dataframe(
                    headers=["Telegram ID", "Nombre", "Username", "RAG asignado"],
                    interactive=False,
                    wrap=False,
                )
                estado_usuarios = gr.Textbox(label="Estado", interactive=False)
            with gr.Column(scale=1):
                usuario_telegram_id = gr.Number(
                    label="Telegram ID del usuario", precision=0
                )
                usuario_rag_dropdown = gr.Dropdown(
                    label="Asignar RAG",
                    choices=[],
                    interactive=True,
                    allow_custom_value=True,
                )
                btn_asignar_rag = gr.Button("✅ Asignar")
                estado_asignacion = gr.Textbox(label="Estado", interactive=False)

        # --- Eventos ---

        async def cargar_todo_rag_tab():
            filas, msg = await listar_rag_configs()
            usuarios, umsg = await listar_usuarios()

            update = lista_colecciones()
            colecciones_qdrant = (
                update.get("choices", []) if isinstance(update, dict) else []
            )

            nombres_modelos = []
            try:
                modelos_filas, _, _ = await listar_modelos_ollama()
                nombres_modelos = [f[0] for f in modelos_filas]
            except Exception as e:
                logger.warning(f"No se pudieron cargar modelos Ollama: {e}")

            nombres_rag = ["— sin asignar —"] + [f[1] for f in filas]

            return (
                filas,
                msg,
                usuarios,
                umsg,
                gr.update(choices=nombres_rag),
                gr.update(choices=colecciones_qdrant),
                gr.update(choices=nombres_modelos),
                gr.update(choices=nombres_modelos),
            )

        _rag_tab_outputs = [
            tabla_rag_configs,
            estado_rag_lista,
            tabla_usuarios,
            estado_usuarios,
            usuario_rag_dropdown,
            rag_collection,
            rag_llm_model,
            rag_embedding_model,
        ]

        rag_configs_tab.select(
            fn=cargar_todo_rag_tab,
            inputs=[],
            outputs=_rag_tab_outputs,
        )
        btn_recargar_configs.click(
            fn=cargar_todo_rag_tab,
            inputs=[],
            outputs=_rag_tab_outputs,
        )

        # Seleccionar fila de la tabla → cargar en editor
        async def seleccionar_config(evt: gr.SelectData, filas):
            if evt.index is None or (hasattr(filas, "empty") and filas.empty):
                return None, "", "", "", "", "", "Selecciona una fila."
            fila = filas.iloc[evt.index[0]].tolist()
            rag_id = fila[0]
            name, collection, prompt, llm, emb, msg = await cargar_rag_config(
                int(rag_id)
            )
            return rag_id, name, collection, prompt, llm, emb, msg

        tabla_rag_configs.select(
            fn=seleccionar_config,
            inputs=[tabla_rag_configs],
            outputs=[
                rag_id_state,
                rag_nombre,
                rag_collection,
                rag_system_prompt,
                rag_llm_model,
                rag_embedding_model,
                estado_rag_editor,
            ],
        )

        # Guardar — actualiza tabla y dropdown de usuarios
        async def guardar_y_actualizar(rag_id, nombre, collection, prompt, llm, emb):
            msg, filas = await guardar_rag_config(
                rag_id, nombre, collection, prompt, llm, emb
            )
            nombres_rag = ["— sin asignar —"] + [f[1] for f in filas]
            nuevo_id = rag_id
            if not rag_id:
                fila = next((f for f in filas if f[1] == nombre), None)
                nuevo_id = fila[0] if fila else None
            return msg, filas, gr.update(choices=nombres_rag), nuevo_id

        btn_guardar_config.click(
            fn=guardar_y_actualizar,
            inputs=[
                rag_id_state,
                rag_nombre,
                rag_collection,
                rag_system_prompt,
                rag_llm_model,
                rag_embedding_model,
            ],
            outputs=[
                estado_rag_editor,
                tabla_rag_configs,
                usuario_rag_dropdown,
                rag_id_state,
            ],
        )

        # Eliminar — actualiza tabla y dropdown de usuarios
        async def eliminar_y_actualizar(rag_id):
            msg, filas = await eliminar_rag_config(rag_id)
            nombres_rag = ["— sin asignar —"] + [f[1] for f in filas]
            return msg, filas, gr.update(choices=nombres_rag)

        btn_eliminar_config.click(
            fn=eliminar_y_actualizar,
            inputs=[rag_id_state],
            outputs=[estado_rag_editor, tabla_rag_configs, usuario_rag_dropdown],
        )

        # Nueva config — limpiar editor
        btn_nueva_config.click(
            fn=lambda: (None, "", "", "", "", "", "Editor listo para nueva config."),
            outputs=[
                rag_id_state,
                rag_nombre,
                rag_collection,
                rag_system_prompt,
                rag_llm_model,
                rag_embedding_model,
                estado_rag_editor,
            ],
        )

        # Limpiar editor
        btn_limpiar_editor.click(
            fn=lambda: (None, "", "", "", "", "", ""),
            outputs=[
                rag_id_state,
                rag_nombre,
                rag_collection,
                rag_system_prompt,
                rag_llm_model,
                rag_embedding_model,
                estado_rag_editor,
            ],
        )

        # Seleccionar usuario → autorellenar telegram_id y rag actual
        async def seleccionar_usuario(evt: gr.SelectData, filas):
            if evt.index is None or (hasattr(filas, "empty") and filas.empty):
                return None, None
            fila = filas.iloc[evt.index[0]].tolist()
            telegram_id = fila[0]
            rag_name = fila[3]
            return telegram_id, gr.update(value=rag_name)

        tabla_usuarios.select(
            fn=seleccionar_usuario,
            inputs=[tabla_usuarios],
            outputs=[usuario_telegram_id, usuario_rag_dropdown],
        )

        # Asignar RAG a usuario
        async def asignar(telegram_id, rag_nombre_sel, filas_configs):
            if hasattr(filas_configs, "itertuples"):
                filas = filas_configs.values.tolist()
            else:
                filas = filas_configs or []
            rag_id = next((f[0] for f in filas if f[1] == rag_nombre_sel), None)
            if not rag_id:
                return "❌ RAG no encontrado.", []
            return await asignar_rag_a_usuario(int(telegram_id), rag_id)

        btn_asignar_rag.click(
            fn=asignar,
            inputs=[usuario_telegram_id, usuario_rag_dropdown, tabla_rag_configs],
            outputs=[estado_asignacion, tabla_usuarios],
        )

    with gr.Tab("⚙️ Ajustes") as ajustes_tab:
        with gr.Accordion("🔒 Seguridad", open=False):
            verify_ssl_checkbox = gr.Checkbox(
                label="Verificar certificados SSL",
                value=config.VERIFY_SSL,
                info="Desactiva esto si usas certificados "
                     "autofirmados en tu red local.",
            )
            estado_ssl = gr.Textbox(label="Estado", interactive=False)
            verify_ssl_checkbox.change(
                fn=lambda v: set_verify_ssl(v)
                or (
                    "✅ Verificación SSL activada"
                    if v
                    else "⚠️ Verificación SSL desactivada"
                ),
                inputs=[verify_ssl_checkbox],
                outputs=[estado_ssl],
            )

        with gr.Accordion("🗄️ Migraciones BD", open=False):
            tabla_migraciones = gr.Dataframe(
                headers=["Fichero", "Estado", "Aplicada el"],
                interactive=False,
                wrap=False,
            )
            estado_migraciones = gr.Textbox(label="Estado", interactive=False)
            btn_ejecutar_migraciones = gr.Button(
                "▶️ Ejecutar pendientes", variant="primary"
            )
            btn_recargar_migraciones = gr.Button("🔄 Actualizar estado")

            btn_ejecutar_migraciones.click(
                fn=ejecutar_migraciones,
                inputs=[],
                outputs=[estado_migraciones, tabla_migraciones],
            )
            btn_recargar_migraciones.click(
                fn=cargar_estado_migraciones,
                inputs=[],
                outputs=[tabla_migraciones, estado_migraciones],
            )
            ajustes_tab.select(
                fn=cargar_estado_migraciones,
                inputs=[],
                outputs=[tabla_migraciones, estado_migraciones],
            )

        with gr.Accordion("🦙 Ollama", open=False):
            llm_api_base = gr.Textbox(
                label="URL base de la API de Ollama",
                value=LLM_API_BASE,
                interactive=True,
            )
            llm_api_key = gr.Textbox(
                label="API Key de la API de Ollama",
                interactive=True,
            )

        with gr.Accordion("📦 Modelos instalados", open=True):
            tabla_modelos = gr.Dataframe(
                headers=["Modelo", "Tamaño", "Parámetros", "Cuantización"],
                interactive=False,
                wrap=False,
            )
            with gr.Row():
                input_modelo = gr.Textbox(
                    label="Descargar modelo de Ollama",
                    placeholder="llama3:8b",
                    interactive=True,
                )
                descargar_btn = gr.Button("⬇️ Descargar")
            estado_descarga = gr.Textbox(
                label="Estado de la descarga", interactive=False
            )
            descargar_btn.click(
                fn=streamed_model_download,
                inputs=input_modelo,
                outputs=estado_descarga,
            )
            with gr.Row():
                modelo_a_eliminar = gr.Textbox(
                    label="Nombre del modelo a eliminar",
                    placeholder="llama3:8b",
                    interactive=True,
                )
                eliminar_modelo_btn = gr.Button("🗑 Eliminar modelo", variant="stop")
            estado_modelos = gr.Textbox(label="Estado", interactive=False)

            eliminar_modelo_btn.click(
                fn=eliminar_modelo_ollama,
                inputs=[modelo_a_eliminar],
                outputs=[estado_modelos, tabla_modelos],
            )

        with gr.Accordion("🔀 Langflow", open=False):
            tabla_flows = gr.Dataframe(
                headers=["ID", "Nombre", "Descripción", "Estado"],
                interactive=False,
                wrap=True,
            )
            flow_mapping = gr.State({})
            flow_dropdown = gr.Dropdown(
                label="Flow activo",
                choices=[],
                interactive=True,
            )
            btn_activar_flow = gr.Button("✅ Usar este flow")
            estado_flow = gr.Textbox(label="Estado", interactive=False)

            btn_activar_flow.click(
                fn=cambiar_flow_activo,
                inputs=[flow_dropdown, flow_mapping],
                outputs=[estado_flow],
            )

        ajustes_tab.select(
            fn=cargar_ajustes,
            inputs=[],
            outputs=[
                tabla_modelos,
                estado_modelos,
                tabla_flows,
                estado_flow,
                flow_dropdown,
                flow_mapping,
            ],
        )

if __name__ == "__main__":
    logger.info(
        "Iniciando el flujo de procesamiento de RAG Feeder en un hilo separado..."
    )

    rag_thread = threading.Thread(target=feed_rag, daemon=True)
    rag_thread.start()

    logger.info("Proceso RAG iniciado. Montando la aplicación FastAPI/Gradio...")

    gradio_app = gr.mount_gradio_app(fastapi_app, blocks=iface, path="", root_path="")

    uvicorn.run(
        gradio_app,
        host=GRADIO_SERVER_NAME,
        port=GRADIO_SERVER_PORT,
        log_config=config.get_logging_config(),
    )

    logger.info("Aplicación Uvicorn/Gradio finalizada.")