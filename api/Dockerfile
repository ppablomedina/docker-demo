# syntax=docker/dockerfile:1

# ---------- Etapa 1: builder ----------
# Aquí instalamos dependencias en un entorno virtual. Esta etapa NO llega
# a la imagen final: solo nos quedamos con el resultado (el venv).
FROM python:3.12-slim AS builder

# ARG solo existe durante el build, no en el contenedor final
ARG APP_ENV=production

WORKDIR /build

# Copiamos primero solo requirements.txt: si el código cambia pero las
# dependencias no, Docker reutiliza la capa de "pip install" (cache de capas)
COPY requirements.txt .

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# ---------- Etapa 2: runtime ----------
# Imagen final: mucho más pequeña, sin compiladores ni caches de pip
FROM python:3.12-slim AS runtime

# ENV sí persiste en el contenedor en ejecución
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Usuario no root: buena práctica de seguridad
RUN groupadd --gid 1000 appuser && useradd --uid 1000 --gid appuser --shell /bin/sh appuser

WORKDIR /app

# Copiamos el entorno virtual ya construido desde la etapa anterior
COPY --from=builder /opt/venv /opt/venv
COPY . .

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Docker usará esto para marcar el contenedor como healthy/unhealthy
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health', timeout=2)" || exit 1

# ENTRYPOINT fija el binario; CMD da los argumentos por defecto (sobreescribibles
# con `docker run ... otraCosa` o en docker-compose con `command:`)
ENTRYPOINT ["gunicorn"]
CMD ["--bind", "0.0.0.0:8000", "--workers", "2", "app:app"]
