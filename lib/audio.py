import asyncio
import io
import logging
import mimetypes
import os
from datetime import datetime
from typing import Optional, cast

import httpx
from mutagen import id3
from pydub import AudioSegment

from .config import STT_API_URL, TTS_API_URL, TTS_VOICE, get_verify_ssl
from .files import sanitize_filename
from .md import convert_to_text
from .text import hacer_texto_legible

logger = logging.getLogger(__name__)

# directorio donde pondremos los MP3 que servirá FastAPI
STATIC_AUDIO_DIR = "/tmp/gradio_static"
os.makedirs(STATIC_AUDIO_DIR, exist_ok=True)


class AudioManager:
    def __init__(self, tts_url: str, stt_url: str) -> None:
        self.stt_url = stt_url
        self.tts_url = tts_url

    async def transcribe(self, file_path: str) -> Optional[str]:
        """
        Carga un archivo de audio como 'multipart/form-data' y lo transcribe.
        Asegura el manejo explícito de Content-Type para evitar el error 404.
        """
        file_handle = None

        # httpx.AsyncClient con un timeout generoso
        async with httpx.AsyncClient(timeout=60, verify=get_verify_ssl()) as client:
            try:
                # 1. Abrir el archivo en modo binario
                file_handle = open(file_path, "rb")

                # 2. Determinar el nombre base del archivo
                filename = os.path.basename(file_path)

                # 3. Determinar el tipo MIME
                mime_type, _ = mimetypes.guess_type(file_path)
                if mime_type is None:
                    # El comando curl usaba audio/mpeg; lo forzamos si es necesario
                    mime_type = "audio/mpeg"

                    # 4. Estructurar el diccionario 'files' con el formato exacto.
                # El campo de formulario es 'audio_file', el valor es la tupla:
                # (nombre_del_archivo, contenido_binario, tipo_mime_explícito)
                files = {"audio_file": (filename, file_handle, mime_type)}

                logger.info(
                    f"Enviando solicitud a: {self.stt_url} con archivo: {filename}"
                )

                # 5. Realizar la petición POST
                headers = {"Accept": "application/json"}
                response = await client.post(
                    self.stt_url,
                    files=files,
                    params={
                        "encode": "true",
                        "task": "transcribe",
                        "output": "txt",
                    },
                    headers=headers,  # <--- Añadir esto
                )

                # 6. Levantar excepción para códigos de estado 4xx/5xx
                response.raise_for_status()

                # Devolver el texto de la respuesta
                return response.text

            except httpx.HTTPStatusError as e:
                # Manejo de errores 404, 400, etc.
                # Este es el bloque que captura el 404
                logger.error(
                    f"Error HTTP en {self.stt_url}: {e.response.status_code} "
                    f"{e.response.reason_phrase} - {e.request.url}"
                )
                return None

            except Exception as e:
                # Manejar errores de conexión, disco, etc.
                logger.error(f"{self.stt_url}: Error inesperado: {e}")
                return None

            finally:
                # 7. ¡CRUCIAL! Asegurar que el archivo se cierre.
                if file_handle:
                    file_handle.close()

    async def speech(
        self, file_path: str, title: str = "", album: str = "", voice: str = TTS_VOICE
    ):
        """
        Carga un documento, lo convierte a audio utilizando un servicio de TTS y
        devuelve una lista de las rutas de los archivos de audio generados.
        """
        try:
            # 1. Convertir el documento a texto
            fragments = convert_to_text(file_path)

            if not fragments:
                logger.warning(
                    "El texto está vacío o no se encontraron fragmentos con títulos."
                )
                return []

            # 2. Lista para almacenar las rutas de los archivos de audio
            audio_file_paths = []

            async with httpx.AsyncClient(
                timeout=300, verify=get_verify_ssl()
            ) as client:
                tasks = []
                for i, fragment in enumerate(fragments):
                    logger.info(
                        f"Sección {i + 1}. Título: {fragment['title']}. "
                        f"Contenido: {fragment['content'][:100]}..."
                    )
                    texto_a_leer = hacer_texto_legible(
                        f"{fragment['title']}. {fragment['content']}"
                    )
                    logger.info(f"URL: {self.tts_url}")
                    tasks.append(
                        client.post(
                            f"{self.tts_url}",
                            data={
                                "text": texto_a_leer,
                                "speaker_name": voice,
                                "language_name": "es",
                            },
                        )
                    )

                # 3. Espera a que todas las solicitudes se completen
                responses = await asyncio.gather(*tasks, return_exceptions=True)

                for i, response in enumerate(responses):
                    logger.info(f"Procesando la parte {i + 1}: {response}")
                    if isinstance(response, Exception):
                        logger.error(f"Error en la parte {i + 1}: {response}")
                        continue

                    try:
                        http_response = cast(httpx.Response, response)
                        http_response.raise_for_status()

                        fragment_title = fragments[i]["title"]
                        safe_title = sanitize_filename(f"{i + 1} - {fragment_title}")
                        while safe_title.endswith("."):
                            safe_title = safe_title[: len(safe_title) - 1]

                        wav_bytes = http_response.content

                        # Lee el WAV desde la memoria
                        wav_audio = AudioSegment.from_file(
                            io.BytesIO(wav_bytes), format="wav"
                        )

                        # Genera la ruta para el archivo MP3
                        temp_audio_file = os.path.join(
                            os.path.dirname(file_path), f"{safe_title}.mp3"
                        )

                        # Exporta a MP3. Este paso crea el archivo en el disco.
                        # No es necesario usar aiofiles aquí porque pydub ya
                        # se encarga del I/O.
                        wav_audio.export(temp_audio_file, format="mp3")

                        # Ahora añade las etiquetas ID3 al archivo MP3 ya existente.
                        try:
                            tags = id3.ID3(temp_audio_file)
                        except id3.ID3NoHeaderError:
                            tags = id3.ID3()

                        tags.add(
                            id3.TIT2(
                                encoding=3,
                                text=title or f"{album} ({i + 1}/{len(responses)})",
                            )
                        )
                        tags.add(id3.TPE1(encoding=3, text=f"AI Voice ({voice})"))
                        tags.add(id3.TALB(encoding=3, text=album))
                        tags.add(id3.TRCK(encoding=3, text=f"{i + 1}/{len(responses)}"))
                        tags.add(
                            id3.TDRC(
                                encoding=3, text=datetime.now().strftime("%Y-%m-%d")
                            )
                        )

                        # Guarda las etiquetas en el archivo MP3
                        tags.save(temp_audio_file)

                        audio_file_paths.append(temp_audio_file)
                        logger.info(
                            f"Archivo MP3 y etiquetas guardadas en: {temp_audio_file}"
                        )

                    except Exception as e:
                        logger.exception(
                            f"Error procesando la respuesta para la parte {i + 1}: {e}"
                        )
                        continue

            if not audio_file_paths:
                logger.error("No se pudo generar ningún audio. Revisa los logs.")
                return []

            logger.info(f"Audios generados y guardados: {audio_file_paths}")
            return audio_file_paths

        except httpx.HTTPStatusError as e:
            logger.error(
                "Error HTTP al llamar al servicio TTS: "
                f"{e.response.status_code} - {e.response.text}"
            )
            return []
        except httpx.RequestError as e:
            logger.error(f"Error de red al conectar con el servicio TTS: {e}")
            return []
        except Exception as e:
            logger.error(
                f"Ocurrió un error inesperado en el método speech: {e}", exc_info=True
            )
            return []


audio = AudioManager(TTS_API_URL, STT_API_URL)
