import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from lib.audio import STATIC_AUDIO_DIR

fastapi_app = FastAPI()


@fastapi_app.get("/audio/{fname}")
def serve_audio(fname: str):
    """
    Endpoint para servir los audios generados.
    URL de ejemplo: /audio/reconocimiento-facial.md_parte_1.mp3
    """
    safe_name = os.path.basename(fname)
    file_path = os.path.join(STATIC_AUDIO_DIR, safe_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, media_type="audio/mpeg")
