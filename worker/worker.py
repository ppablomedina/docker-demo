"""
Worker que consume tareas de Redis y escribe el resultado en Postgres.

Ejecuta este loop en un contenedor aparte del API a propósito: así puedes
escalarlo de forma independiente con `docker compose up --scale worker=3`.
"""
import json
import os
import time

import psycopg2
import redis

REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))
REDIS_QUEUE_NAME = os.environ.get("REDIS_QUEUE_NAME", "tasks_queue")

PG_HOST = os.environ.get("POSTGRES_HOST", "postgres")
PG_PORT = os.environ.get("POSTGRES_PORT", 5432)
PG_DB = os.environ.get("POSTGRES_DB", "tasks_db")
PG_USER = os.environ.get("POSTGRES_USER", "demo_user")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "demo_pass")

POLL_INTERVAL = float(os.environ.get("WORKER_POLL_INTERVAL_SECONDS", 2))
PROCESSING_SECONDS = float(os.environ.get("WORKER_PROCESSING_SECONDS", 1))


def get_redis(retries=10, delay=2):
    last_error = None
    for _ in range(retries):
        try:
            client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
            client.ping()
            return client
        except redis.exceptions.ConnectionError as exc:
            last_error = exc
            time.sleep(delay)
    raise last_error


def get_pg_connection(retries=10, delay=2):
    last_error = None
    for _ in range(retries):
        try:
            return psycopg2.connect(
                host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASSWORD
            )
        except psycopg2.OperationalError as exc:
            last_error = exc
            time.sleep(delay)
    raise last_error


def process_task(task):
    """Simula trabajo real (aquí podrías llamar a un pipeline de ETL, un LLM, etc.)"""
    time.sleep(PROCESSING_SECONDS)
    return task["payload"].upper()[::-1]


def main():
    print(f"[worker] arrancando, escuchando cola '{REDIS_QUEUE_NAME}'", flush=True)
    r = get_redis()
    conn = get_pg_connection()

    while True:
        item = r.blpop(REDIS_QUEUE_NAME, timeout=5)
        if item is None:
            continue

        _, raw = item
        task = json.loads(raw)
        print(f"[worker] procesando tarea {task['id']}", flush=True)

        result = process_task(task)

        with conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE tasks SET status = 'done', result = %s, processed_at = NOW() "
                "WHERE id = %s",
                (result, task["id"]),
            )
        print(f"[worker] tarea {task['id']} completada", flush=True)


if __name__ == "__main__":
    main()
