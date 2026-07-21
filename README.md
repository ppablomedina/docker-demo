# Docker Feature Lab 🐳

Un proyecto de tamaño medio, en Python, pensado **para aprender Docker de verdad**
construyendo algo real: una mini plataforma de procesamiento de tareas.

```
Cliente → API (Flask) → Redis (cola) → Worker (Python) → Postgres (resultados)
                                              ↑
                                         Adminer (UI opcional, perfil "tools")
```

No es un "hello world". Es un sistema con 4 servicios que se comunican entre sí,
para que puedas tocar con las manos: builds multi-stage, healthchecks, redes,
volúmenes, variables de entorno, límites de recursos, perfiles, logs, etc.

---

## 1. Requisitos

- Docker Engine 24+ y Docker Compose v2 (`docker compose version`)
- Nada de Python instalado en tu máquina: todo corre dentro de contenedores.

## 2. Arranque rápido

```bash
cp .env.example .env
docker compose up --build
```

- API: http://localhost:8000/health
- Adminer (opcional, UI de la base de datos): `docker compose --profile tools up -d adminer`
  → http://localhost:8080 (sistema: PostgreSQL, servidor: postgres, usuario/clave en `.env`)

Prueba a crear una tarea:

```bash
curl -X POST http://localhost:8000/tasks -H "Content-Type: application/json" \
     -d '{"payload": "procesa este texto"}'

curl http://localhost:8000/tasks
```

Para bajar todo: `docker compose down` (añade `-v` para borrar también los volúmenes).

---

## 3. Mapa de características Docker (dónde está cada una)

| # | Característica | Dónde se ve | Por qué importa |
|---|---|---|---|
| 1 | **Multi-stage build** | `api/Dockerfile`, `worker/Dockerfile` | Separa la etapa de compilación/instalación de la imagen final → imágenes más pequeñas y sin herramientas de build en producción |
| 2 | **Cache de capas** | Orden de `COPY requirements.txt` antes de `COPY . .` | Docker reutiliza la capa de `pip install` si el código cambia pero las dependencias no |
| 3 | **`.dockerignore`** | `.dockerignore` | Evita meter `__pycache__`, `.git`, `.env` dentro de la imagen |
| 4 | **`ARG` vs `ENV`** | `api/Dockerfile` (`ARG APP_ENV`) | `ARG` solo existe en build-time; `ENV` persiste en el contenedor en ejecución |
| 5 | **Usuario no root** | `USER appuser` en ambos Dockerfile | Buena práctica de seguridad: nunca correr como root si no es necesario |
| 6 | **`HEALTHCHECK`** | `api/Dockerfile` y `docker-compose.yml` (Postgres/Redis) | Docker sabe si el contenedor está realmente "sano", no solo "corriendo" |
| 7 | **`ENTRYPOINT` + `CMD`** | ambos Dockerfile | `ENTRYPOINT` fija el binario, `CMD` da argumentos por defecto sobreescribibles |
| 8 | **Redes personalizadas** | `docker-compose.yml` → `networks:` | Los servicios se resuelven por nombre (`redis`, `postgres`) gracias al DNS interno de Docker |
| 9 | **Volúmenes con nombre** | `postgres_data` | Persistencia de datos aunque el contenedor se destruya |
| 10 | **Bind mounts (modo dev)** | `docker-compose.override.yml` | Monta tu código local dentro del contenedor para recargar en caliente |
| 11 | **`depends_on` con condición** | `condition: service_healthy` | El API/worker no arrancan hasta que Postgres/Redis estén realmente listos, no solo "iniciados" |
| 12 | **Variables de entorno vía `.env`** | `.env.example` + `env_file` | Configuración fuera del código, distinta por entorno |
| 13 | **Perfiles de Compose** | `profiles: ["tools"]` en `adminer` | Servicios opcionales que no arrancan por defecto |
| 14 | **Límites de recursos** | `deploy.resources.limits` | Simula restricciones de CPU/memoria como en producción |
| 15 | **Políticas de reinicio** | `restart: unless-stopped` | Qué hace Docker si un contenedor muere |
| 16 | **Logging driver** | `logging:` en `api` | Controla rotación y tamaño de logs para no llenar el disco |
| 17 | **Publicación de puertos** | `ports:` | Diferencia entre puerto del host y puerto del contenedor |
| 18 | **Multiplataforma (buildx)** | sección "Extras" abajo | Cómo construir para `linux/amd64` y `linux/arm64` |
| 19 | **Escalado horizontal** | sección "Extras" abajo | `docker compose up --scale worker=3` |
| 20 | **Inspección y debugging** | sección "Comandos útiles" abajo | `exec`, `logs`, `inspect`, `stats` |

---

## 4. Estructura del proyecto

```
docker-demo/
├── docker-compose.yml          # Orquestación principal
├── docker-compose.override.yml # Overrides para desarrollo (bind mounts, se aplica solo local)
├── .env.example                 # Plantilla de variables de entorno
├── .dockerignore
├── Makefile                     # Atajos de comandos
├── api/
│   ├── Dockerfile               # Multi-stage, no-root, healthcheck
│   ├── requirements.txt
│   └── app.py                   # API Flask: encola tareas, consulta resultados
├── worker/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── worker.py                # Consume la cola de Redis, escribe en Postgres
└── db/
    └── init.sql                 # Se ejecuta automáticamente al crear el volumen de Postgres
```

---

## 5. Comandos útiles para explorar Docker

```bash
# Ver contenedores corriendo y su estado de salud
docker compose ps

# Logs en vivo de un servicio
docker compose logs -f worker

# Entrar dentro de un contenedor
docker compose exec api sh

# Ver consumo de recursos en tiempo real
docker stats

# Inspeccionar la red creada
docker network ls
docker network inspect docker-demo_backend

# Inspeccionar un volumen
docker volume ls
docker volume inspect docker-demo_postgres_data

# Ver el historial de capas de una imagen (para entender el cache)
docker history docker-demo-api

# Ver cuánto pesa cada imagen
docker images | grep docker-demo
```

---

## 6. Extras para seguir aprendiendo

**Escalar el worker horizontalmente** (varias réplicas leyendo de la misma cola):
```bash
docker compose up --scale worker=3 -d
```

**Build multiplataforma con buildx** (útil si desarrollas en Mac ARM pero despliegas en servidores x86):
```bash
docker buildx create --use
docker buildx build --platform linux/amd64,linux/arm64 -t mi-usuario/docker-demo-api ./api
```

**Modo desarrollo con recarga en caliente** (usa el override automáticamente):
```bash
docker compose up   # docker-compose.override.yml se aplica solo si existe en el mismo directorio
```

**Modo "producción" ignorando el override**:
```bash
docker compose -f docker-compose.yml up --build
```

---

## 7. Siguientes pasos sugeridos

1. Rompe algo a propósito (para el contenedor de Postgres) y observa cómo reacciona `restart` y el `depends_on` con `service_healthy`.
2. Cambia `mem_limit` del worker a un valor muy bajo y observa qué pasa (`OOMKilled`).
3. Añade un segundo worker con otra imagen para ver cómo Compose nombra los contenedores al escalar.
4. Publica la imagen del API en un registro (Docker Hub o Artifact Registry de GCP) usando `docker tag` + `docker push`.
