"""
API mínima con Flask.

Responsabilidades:
- POST /tasks  -> guarda la tarea en Postgres (status=queued) y la encola en Redis
- GET  /tasks  -> lista tareas y su estado
- GET  /health -> usado por el HEALTHCHECK de Docker
- GET  /stats  -> cuenta tareas por estado, útil para ver al worker trabajando
"""
import json
import os
import time

import psycopg2
import redis
from flask import Flask, jsonify, request

app = Flask(__name__)

REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))
REDIS_QUEUE_NAME = os.environ.get("REDIS_QUEUE_NAME", "tasks_queue")

PG_HOST = os.environ.get("POSTGRES_HOST", "postgres")
PG_PORT = os.environ.get("POSTGRES_PORT", 5432)
PG_DB = os.environ.get("POSTGRES_DB", "tasks_db")
PG_USER = os.environ.get("POSTGRES_USER", "demo_user")
PG_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "demo_pass")

_redis_client = None


def get_redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    return _redis_client


def get_pg_connection(retries=5, delay=2):
    """Reintenta la conexión: útil mientras Postgres termina de arrancar."""
    last_error = None
    for attempt in range(retries):
        try:
            return psycopg2.connect(
                host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASSWORD
            )
        except psycopg2.OperationalError as exc:
            last_error = exc
            time.sleep(delay)
    raise last_error


@app.get("/health")
def health():
    return jsonify(status="ok"), 200


@app.post("/tasks")
def create_task():
    body = request.get_json(force=True, silent=True) or {}
    payload = body.get("payload")
    if not payload:
        return jsonify(error="'payload' es obligatorio"), 400

    conn = get_pg_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tasks (payload, status) VALUES (%s, 'queued') RETURNING id",
                (payload,),
            )
            task_id = cur.fetchone()[0]
    finally:
        conn.close()

    get_redis().rpush(REDIS_QUEUE_NAME, json.dumps({"id": task_id, "payload": payload}))
    return jsonify(id=task_id, status="queued"), 201


@app.get("/tasks")
def list_tasks():
    conn = get_pg_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, payload, status, result, created_at, processed_at "
                "FROM tasks ORDER BY id DESC LIMIT 50"
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    tasks = [
        {
            "id": r[0],
            "payload": r[1],
            "status": r[2],
            "result": r[3],
            "created_at": r[4].isoformat() if r[4] else None,
            "processed_at": r[5].isoformat() if r[5] else None,
        }
        for r in rows
    ]
    return jsonify(tasks=tasks)


@app.get("/stats")
def stats():
    conn = get_pg_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status")
            rows = cur.fetchall()
    finally:
        conn.close()
    return jsonify(by_status={r[0]: r[1] for r in rows}, queue_length=get_redis().llen(REDIS_QUEUE_NAME))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("API_PORT", 8000)))
