# Gradio App

-----

## Descripción

Esta aplicación web es la interfaz de usuario para tu implementación local del modelo de **Private GPT**. Construida con Gradio, permite a los usuarios interactuar de forma intuitiva con el modelo de lenguaje, realizar consultas, gestionar la base de conocimiento y procesar documentos para contextos específicos, como preguntas tipo test para oposiciones.

-----

## Características Principales

  * **Interacción en Tiempo Real**: Chatea con tu modelo de lenguaje local para obtener respuestas contextualizadas.
  * **Gestión de Base de Conocimiento**: Añade y organiza tus propios documentos para que el modelo los utilice como fuente de información.
  * **Procesamiento de Documentos Versátil**: Soporte para una amplia gama de formatos de archivo, incluyendo PDF, DOCX, Markdown y más.
  * **Enriquecimiento de Datos Estructurados**: Funcionalidad para procesar archivos CSV y añadir contexto o respuestas generadas por la IA.
  * **Transcripción de Audio**: Convierte archivos de audio en texto para su posterior procesamiento o análisis.
  * **Interfaz de Usuario y API**: Accede a las funcionalidades a través de una interfaz Gradio amigable o intégralas en otros sistemas vía API.

-----

## Uso

Puedes interactuar con la aplicación tanto a través de su interfaz de usuario web como mediante su API RESTful.

### Interfaz de Usuario (UI)

La aplicación Gradio presenta varias pestañas para distintas funcionalidades:

  * **❓ Preguntas y Respuestas**: Conversa con el modelo de lenguaje. Realiza preguntas y obtén respuestas generadas a partir de tu base de conocimiento local.
  * **📄 Subir Documentos**: Carga nuevos documentos (como PDF, DOCX, TXT, MD, EPUB, CSV, JSON) que se añadirán a la base de conocimiento. Estos documentos se utilizarán para contextualizar futuras preguntas.
  * **🧠 Base de Conocimiento**: Gestiona y visualiza el estado actual de tu base de conocimiento. Aquí puedes ver los documentos indexados, forzar una reconstrucción de la base de datos de embeddings o purgarla.
  * **📊 Enriquecer CSV**: Sube archivos CSV que contengan preguntas (por ejemplo, de exámenes de oposiciones) y permite que el modelo genere automáticamente contexto o respuestas para campos específicos del CSV.
  * **🔊 Transcribir Audio**: Convierte archivos de audio en texto mediante un servicio de transcripción integrado, permitiendo procesar información verbal en formato textual.
  * **🖼️ ComfyUI**: Procesa imágenes usando workflows de ComfyUI. Los workflows JSON se configuran en `data/config/comfyui/`.

### API

La aplicación expone una API RESTful para la integración programática de sus funcionalidades. Para acceder a la documentación interactiva de la API (Swagger UI), una vez que la aplicación esté en funcionamiento, visita:

`http://localhost:8000/docs` (o la dirección y puerto donde se ejecute tu aplicación).

-----

## Instalación y Configuración

Para poner en marcha la aplicación, sigue estos pasos:

1.  **Requisitos Previos**:

      * [Docker](https://www.docker.com/get-started) y [Docker Compose](https://docs.docker.com/compose/install/) instalados.
      * Acceso a un modelo de lenguaje compatible con Ollama (por ejemplo, `llama3`, `mistral`, etc.) ejecutándose localmente o accesible por red.
      * Modelos de *embeddings* (como `sentence-transformers/all-MiniLM-L6-v2`) si los gestionas por separado o si tu configuración de Ollama no los incluye.

2.  **Clonar el Repositorio**:

    ```bash
    git clone <URL_DE_TU_REPOSITORIO>
    cd gradio-app # O el nombre de tu directorio
    ```

3.  **Configuración del Entorno**:

      * Crea un archivo `.env` en la raíz del proyecto (si no existe) basado en un `.env.example` (si lo proporcionas).
      * Asegúrate de configurar las variables listadas en la sección "Variables de Entorno" a continuación.

4.  **Construir y Ejecutar con Docker Compose**:

    ```bash
    docker compose up --build -d
    ```

      * El comando `--build` se asegura de que las imágenes Docker se construyan (o reconstruyan si hay cambios en el Dockerfile).
      * `-d` ejecuta los servicios en segundo plano.

5.  **Acceder a la Aplicación**:
    Una vez que los contenedores estén levantados, accede a la interfaz de usuario en tu navegador:
    `http://localhost:8000` (o el puerto configurado).

-----

## Variables de Entorno

Estas son las variables de entorno que debes configurar en tu archivo `.env`:

| Variable               | Descripción                                     | Valor por defecto      |
| ---------------------- | ----------------------------------------------- | ---------------------- |
| `DATA_DIR`             | Directorio donde se almacenan los documentos    | `/data`                |
| `LLM_API_BASE`         | URL base de la API de Ollama                    | `http://ollama:11434`  |
| `LLM_MODEL_NAME`       | Nombre del modelo LLM a utilizar                | `llama3:8b`            |
| `LLM_EMBEDDING_MODEL_NAME` | Nombre del modelo de embeddings              | `nomic-embed-text`     |
| `QDRANT_URL`           | URL del servicio Qdrant                         | `http://qdrant:6333`   |
| `GRADIO_SERVER_PORT`   | Puerto para el servidor Gradio                  | `7860`                 |
| `GRADIO_SERVER_NAME`   | Nombre/IP del servidor Gradio                   | `0.0.0.0`              |
| `COMFYUI_API_URL`      | URL de la API de ComfyUI                        | `http://comfyui:8188`  |

-----

## Archivos y directorios importantes

  * `/data`: Directorio de datos montando desde el sistema host.
    * `/data/config`: Archivos de configuración versionables (perfiles regex, projects.json, workflows de ComfyUI).
    * `/data/config/comfyui`: Workflows JSON para ComfyUI.
    * `/data/runtime`: Archivos generados en tiempo de ejecución (API keys, outputs, etc.).
  * `/lib`: Directorio que contiene los módulos de la aplicación:
    * `handlers/`: Módulos de handlers de la UI Gradio (health, ollama, rag, csv, tts, pdf, langflow, comfyui).
    * `audio.py`: Gestiona la transcripción y síntesis de audio.
    * `csvh.py`: Maneja la carga, procesamiento y enriquecimiento de archivos CSV.
    * `qdrant.py`: Administra la base de conocimiento vectorial y las consultas al LLM.
    * `gradioh.py`: Fachada que reexporta los handlers para compatibilidad.
  * `main.py`: Punto de entrada de la aplicación FastAPI/Gradio.
  * `requirements.txt`: Lista de dependencias de Python.

-----

## Contribuciones

¡Las contribuciones son bienvenidas! Si deseas contribuir a este proyecto, por favor, consulta el archivo `CONTRIBUTING.md` para obtener más detalles sobre cómo puedes ayudar.

-----

## Licencia

Este proyecto está licenciado bajo la Licencia MIT. Consulta el archivo `LICENSE` para obtener más detalles.