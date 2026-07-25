# syntax=docker/dockerfile:1
FROM python:3.12-slim

LABEL org.opencontainers.image.title="Proxy File-Server" \
      org.opencontainers.image.description="TCP proxy / file-server with a custom 3-byte handshake and length-prefixed transfer" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.authors="Kassam Dakhlalah"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install dependencies first for layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application source.
COPY . .

# Files uploaded by clients are stored here; mount a volume to persist them.
VOLUME ["/data"]

# proxy_server auto-picks the first free port from 8000; pin it for the container.
EXPOSE 8000
ENTRYPOINT ["python", "proxy_server.py"]
CMD ["--host", "0.0.0.0", "--port", "8000", "--receive-dir", "/data"]
