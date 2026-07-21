-- Este script se ejecuta automáticamente la primera vez que se crea
-- el volumen de datos de Postgres (imagen oficial: /docker-entrypoint-initdb.d/)

CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'queued',
    result TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);
