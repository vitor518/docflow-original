FROM python:3.12-slim

# Tesseract (OCR em português) e Poppler (PDF -> imagem)
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por tesseract-ocr-eng poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Mesmo UID do backend para os dois enxergarem o volume de dados com as mesmas permissões
RUN useradd --uid 10001 --create-home docflow \
    && mkdir -p /data /state && chown 10001:10001 /data /state

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=docflow:docflow *.py config.yaml ./

ENV DOCFLOW_DATA_ROOT=/data \
    DOCFLOW_STATE_DIR=/state \
    PYTHONUNBUFFERED=1
USER docflow
VOLUME ["/data", "/state"]

HEALTHCHECK --interval=60s --timeout=5s --start-period=60s --retries=3 CMD ["python", "healthcheck.py"]
CMD ["python", "watcher.py"]
