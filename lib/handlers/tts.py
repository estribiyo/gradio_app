import asyncio
import os
import shutil
import logging
import gradio as gr
from ..audio import STATIC_AUDIO_DIR, audio
from ..files import create_zip_file_async

logger = logging.getLogger(__name__)


async def read_and_download(file, selected_model):
    if not file:
        return "No se seleccionó archivo.", None

    audio_file_paths = await audio.speech(
        file.name,
        os.path.basename(file.name),
        "Transcrito en web",
        selected_model,
    )

    if not audio_file_paths:
        return "No se pudo generar el audio.", None

    os.makedirs(STATIC_AUDIO_DIR, exist_ok=True)
    copied_paths = []
    for src in audio_file_paths:
        safe_name = os.path.basename(src)
        dest = os.path.join(STATIC_AUDIO_DIR, safe_name)
        shutil.copy2(src, dest)
        copied_paths.append(dest)

    html_parts = []
    for i, dest in enumerate(copied_paths):
        fname = os.path.basename(dest)
        url = f"/audio/{fname}"
        html_parts.append(
            f"""
            <div style="margin-bottom:5px;" id="{i}">
            <a href="{url}" download>
            <h3 style="margin:6px 0;">{os.path.basename(fname)}</h3></a>
            <audio controls style="width:100%;">
                <source src="{url}" type="audio/mpeg">
                Tu navegador no soporta audio.
            </audio>
            </div>
            """
        )
    html_content = "\n".join(html_parts)

    base_name = os.path.splitext(os.path.basename(file.name))[0]
    zip_file_path = f"/tmp/{base_name}.zip"
    await create_zip_file_async(copied_paths, zip_file_path)

    return html_content, zip_file_path


def transcribe_audio(filename):
    try:
        return asyncio.run(audio.transcribe(filename))
    except Exception as e:
        gr.Error(f"{e}")
        return ""
