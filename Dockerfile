# Imagen única para todos los servicios Python del gemelo; cada servicio cambia solo el comando.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=UTC
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY config ./config
ENV GEMELO_CONFIG_DIR=/app/config GEMELO_LAKE_DIR=/data/raw GEMELO_MODELS_DIR=/data/models \
    GEMELO_DATASET=/data/publico/Dataset.xlsx
