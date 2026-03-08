import httpx
import logging
from ..config import (
    COMFYUI_API_URL,
    LANGFLOW_API_URL,
    QDRANT_URL,
    STT_API_URL,
    TESTS_API_BASE_URL,
    TTS_API_URL,
    get_verify_ssl,
)
from ..llm import LLM_API_BASE

logger = logging.getLogger(__name__)


async def check_services_health():
    """Comprueba el estado de todos los servicios del stack."""
    logger.info(f"VERIFY_SSL={get_verify_ssl()}")
    services = [
        {
            "name": "🦙 Ollama",
            "url": f"{LLM_API_BASE}/api/tags",
            "extract": lambda r: f"✅ Online — {len(r.json().get('models', []))} "
                                 "modelos cargados",
        },
        {
            "name": "🗄️ Qdrant",
            "url": f"{QDRANT_URL}/healthz",
            "extract": lambda r: "✅ Online",
        },
        {
            "name": "🔀 Langflow",
            "url": f"{LANGFLOW_API_URL}/health",
            "extract": lambda r: "✅ Online",
        },
        {
            "name": "📢 TTS (Coqui)",
            "url": TTS_API_URL.replace("/api/tts", "/"),
            "extract": lambda r: "✅ Online",
        },
        {
            "name": "👂 STT (Whisper)",
            "url": STT_API_URL.replace("/asr", "/docs"),
            "extract": lambda r: "✅ Online",
        },
        {
            "name": "📝 Tests Backend",
            "url": f"{TESTS_API_BASE_URL}/health",
            "extract": lambda r: "✅ Online",
        },
        {
            "name": "🖼️ ComfyUI",
            "url": f"{COMFYUI_API_URL}",
            "extract": lambda r: "✅ Online",
        },
    ]

    lines = []
    async with httpx.AsyncClient(timeout=5, verify=get_verify_ssl()) as client:
        for svc in services:
            try:
                r = await client.get(svc["url"])
                r.raise_for_status()
                status = svc["extract"](r)
            except httpx.TimeoutException:
                status = "⏱️ Timeout"
            except httpx.ConnectError:
                status = "❌ No responde"
            except Exception as e:
                status = f"⚠️ Error — {e}"
            lines.append(f"{svc['name']}: {status}\n   └─ {svc['url']}")

    return "\n".join(lines)
