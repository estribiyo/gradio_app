FROM python:3.11-slim

# Instalar dependencias comunes del sistema operativo
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-spa \
    poppler-utils \
    libchm-dev \
    build-essential \
    ffmpeg \
    pandoc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copia el archivo requirements.txt e instala las dependencias específicas
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copia el resto del código de la aplicación.
COPY . .

# Comando por defecto para ejecutar la aplicación.
CMD ["python", "main.py"]
