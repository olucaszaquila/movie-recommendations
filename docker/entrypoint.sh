#!/bin/sh
set -e

echo "Aplicando migrations..."
alembic upgrade head

if [ "${SEED_ON_STARTUP:-true}" = "true" ]; then
    echo "Populando o banco (ignorado se já houver dados)..."
    python -m app.seed
fi

echo "Iniciando a API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
