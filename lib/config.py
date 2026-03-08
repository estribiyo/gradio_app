# Usamos los mismos nombres de variables para la configuración
import logging
import logging.config
import os
import json
import sys
import httpx

from dotenv import load_dotenv

load_dotenv()  # Cargar el archivo .env


def get_logging_config():
    """
    Devuelve un diccionario de configuración de logging unificado, forzando
    el formato corto para todos los loggers, incluido el de acceso de Uvicorn.
    """
    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            # 1. Tu Formatter personalizado (General: fecha corta)
            "custom_formatter": {
                "format": "%(asctime)s - %(levelname)7s - %(name)s - %(message)s",
                "datefmt": "%d/%m %H:%M:%S",
            },
            # 2. Formatter para Uvicorn.access
            # (CRÍTICO: Redefinimos el formato de la línea)
            # Para que Uvicorn imprima la información de acceso, necesita estos campos.
            "uvicorn_access_formatter": {
                "()": "uvicorn.logging.AccessFormatter",  # Usamos la clase de Uvicorn
                "fmt": "%(asctime)s - %(levelname)7s - %(name)s "
                '- "%(request_line)s" %(status_code)s',
                "datefmt": "%d/%m %H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "custom_formatter",
                "stream": sys.stdout,
            },
            # Handler específico para el acceso de Uvicorn,
            # usando el formatter específico
            "uvicorn_access_console": {
                "class": "logging.StreamHandler",
                "formatter": "uvicorn_access_formatter",
                "stream": sys.stdout,
            },
        },
        "loggers": {
            # Logger raíz: Captura todo lo demás.
            "": {
                "handlers": ["console"],
                "level": "INFO",
                "propagate": False,
            },
            # 🎯 Uvicorn.access: Forzamos el uso del handler con el AccessFormatter.
            "uvicorn.access": {
                "handlers": ["uvicorn_access_console"],
                "level": "INFO",
                "propagate": False,
            },
            # uvicorn.error: Mensajes de inicio del servidor
            "uvicorn.error": {
                "handlers": ["console"],
                "level": "INFO",
                "propagate": False,
            },
            # Reducir niveles de librerías para evitar el formato largo con milisegundos
            "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
            "httpcore": {
                "handlers": ["console"],
                "level": "WARNING",
                "propagate": False,
            },
            # ... (otros loggers)
        },
    }
    return config


# Configura el logger raíz del proceso padre
logging.config.dictConfig(get_logging_config())

logger = logging.getLogger(__name__)

DATA_DIR = os.getenv("DATA_DIR", f"{os.path.dirname(__file__)}/../data")
CONFIG_DIR = os.path.join(DATA_DIR, "config")
RUNTIME_DIR = os.path.join(DATA_DIR, "runtime")
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(RUNTIME_DIR, exist_ok=True)
# HASH_CACHE_FILE = pathlib.Path(f"{DATA_DIR}/file_hashes.json")
API_KEY_STORAGE_PATH = os.path.join(RUNTIME_DIR, "langflow_api_key")
LANGFLOW_API_KEY = os.getenv("LANGFLOW_API_KEY")
LANGFLOW_API_URL = os.getenv("LANGFLOW_API_URL", "http://langflow:8000")
LANGFLOW_FLOW_ID = os.getenv("LANGFLOW_FLOW_ID")
host_url = os.getenv("TTS_API_URL", "http://tts:5002")
TTS_API_URL = f"{host_url}/api/tts"
host_url = os.getenv("STT_API_URL", "http://stt:9000")
STT_API_URL = f"{host_url}/asr"
GRADIO_SERVER_NAME = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0")
GRADIO_SERVER_PORT = int(os.getenv("GRADIO_SERVER_PORT", "7860"))
TTS_VOICE = os.getenv("TTS_VOICE", "tux")
TESTS_API_BASE_URL = os.getenv("TESTS_API_BASE_URL", "http://TestsBackend:3050")
TESTS_API_EMAIL = os.getenv("TESTS_API_EMAIL", "admin@example.com")
TESTS_API_PASSWORD = os.getenv("TESTS_API_PASSWORD")
if not TESTS_API_PASSWORD:
    logger.warning("⚠️  TESTS_API_PASSWORD no está definida en el entorno.")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")

COMFYUI_API_URL = os.getenv("COMFYUI_API_URL", "http://comfyui:8188")

VERIFY_SSL = os.getenv("VERIFY_SSL", "true").lower() != "false"
N8N_RAG_WEBHOOK_URL = os.getenv(
    "N8N_RAG_WEBHOOK_URL", "https://n8n.javierpais.es/webhook/rag"
)
N8N_RAG_WEBHOOK_TOKEN = os.getenv("N8N_RAG_WEBHOOK_TOKEN", "")
POSTGRES_HOST=os.get_env("POSTGRES_HOST","localhost")
POSTGRES_PASSWORD=os.get_env("POSTGRES_PASSWORD","pass")
POSTGRES_PORT=os.get_env("POSTGRES_PORT","5432")
POSTGRES_USER=os.get_env("POSTGRES_USER","user")
CHATBOT_DB=os.get_env("CHATBOT_DB","ai_chats")

def get_httpx_client(timeout: float = 30):
    """Crea un cliente httpx con verify configurado según VERIFY_SSL."""
    return httpx.AsyncClient(timeout=timeout, verify=VERIFY_SSL)


DATABASE_URL = os.getenv(
    "DATABASE_URL", f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{CHATBOT_DB}"
)

projects = {}
projects_file = os.path.join(CONFIG_DIR, "projects.json")
if os.path.exists(projects_file):
    with open(projects_file, "r") as f:
        projects = json.load(f)
else:
    for key in os.environ:
        logger.info(f"{key}: {os.environ[key]}")
        if key.startswith("PROJECT_"):
            num = key.split("_")[1]
            projects[os.getenv(key)] = os.getenv(f"VECTORDB_{num}")

    with open(projects_file, "w") as f:
        json.dump(projects, f)

LETRAS = {
    "A": "a",
    "B": "be",
    "C": "ce",
    "D": "de",
    "E": "e",
    "F": "efe",
    "G": "ge",
    "H": "hache",
    "I": "i",
    "J": "jota",
    "K": "ka",
    "L": "ele",
    "M": "eme",
    "N": "ene",
    "Ñ": "eñe",
    "O": "o",
    "P": "pe",
    "Q": "cu",
    "R": "erre",
    "S": "ese",
    "T": "te",
    "U": "u",
    "V": "uve",
    "W": "uve doble",
    "X": "equis",
    "Y": "i griega",
    "Z": "zeta",
}

# Lista de extensiones que Pandoc puede manejar de forma nativa
PANDOC_EXTS = [
    ".docx",
    ".odt",
    ".epub",
    ".html",
    ".tex",
    ".rst",
    ".adoc",
    ".rtf",
    ".md",
]

# Lista de nombres de los meses en español
MESES = [
    "",
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]

SIGLAS = {
    "UCD": "u - ce - dé",
    "PSOE": "pe - soe",
    "UGT": "u - ge - té",
    "CSIC": "ce - sic",
    "ONU": "onu",
    "UE": "Unión Europea",  # si prefieres deletreado
}


async def save_settings(api_key, rag_endpoint):
    if api_key:
        os.environ["RAG_API_KEY"] = api_key
    else:
        os.environ.pop("RAG_API_KEY", None)
    if rag_endpoint:
        os.environ["RAG_ENDPOINT"] = rag_endpoint
    else:
        os.environ.pop("RAG_ENDPOINT", None)


def set_verify_ssl(value: bool):
    global VERIFY_SSL
    VERIFY_SSL = value


def get_verify_ssl() -> bool:
    return VERIFY_SSL
