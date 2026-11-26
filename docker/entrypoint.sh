#!/bin/sh
# Arranque del contenedor: aplica migraciones y levanta Gunicorn.
set -e

# Espera a que MySQL acepte conexiones (máx. ~60 s) y aplica las migraciones
intentos=0
until python manage.py migrate --noinput; do
    intentos=$((intentos + 1))
    if [ "$intentos" -ge 12 ]; then
        echo "No se pudo conectar a la base de datos. Revisa las variables DB_*." >&2
        exit 1
    fi
    echo "Base de datos no disponible, reintentando en 5 s... ($intentos/12)"
    sleep 5
done

exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-3}" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
