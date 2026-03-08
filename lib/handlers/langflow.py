import logging

import gradio as gr
from ..langflow import listar_flows, set_flow
from .ollama import listar_modelos_ollama

logger = logging.getLogger(__name__)


async def cargar_flows():
    """Carga los flows de Langflow y devuelve tabla y dropdown."""

    filas, msg = await listar_flows()
    nombres = {f"{f[1]} ({f[0][:8]}...)": f[0] for f in filas}
    return (
        filas,
        msg,
        gr.update(choices=list(nombres.keys()), value=None),
    )


async def cambiar_flow_activo(seleccion: str, mapping_state: dict):
    """Cambia el flow activo en Langflow."""

    if not seleccion or seleccion not in mapping_state:
        return "⚠️ Selecciona un flow primero."

    flow_id = mapping_state[seleccion]
    set_flow(flow_id)
    gr.Info(f"Flow activo cambiado a '{seleccion}'.")
    return f"✅ Flow activo: {seleccion} ({flow_id})"


async def cargar_ajustes():
    modelos_filas, modelos_msg, modelos_dropdown = await listar_modelos_ollama()
    flows_filas, flows_msg, flows_dropdown = await cargar_flows()
    nombres = {f"{f[1]} ({f[0][:8]}...)": f[0] for f in flows_filas}
    return (
        modelos_filas,
        modelos_msg,
        flows_filas,
        flows_msg,
        flows_dropdown,
        nombres,
    )
