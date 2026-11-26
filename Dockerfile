# ---------- Etapa 1: compilar dependencias (mysqlclient necesita compilador) ----------
FROM python:3.14-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential pkg-config default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt


# ---------- Etapa 2: imagen final, liviana ----------
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

# Solo la librería cliente de MySQL (sin compiladores)
RUN apt-get update \
    && apt-get install -y --no-install-recommends libmariadb3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

COPY . .

# Archivos estáticos (CSS, JS, imágenes) listos dentro de la imagen.
# Valores temporales: collectstatic no se conecta a la base de datos.
RUN SECRET_KEY=build DB_NAME=build DB_USER=build DEBUG=False \
    python manage.py collectstatic --noinput

# Script de arranque (se normaliza el fin de línea por si viene de Windows)
RUN sed -i 's/\r$//' docker/entrypoint.sh && chmod +x docker/entrypoint.sh

# Usuario sin privilegios
RUN useradd --create-home --uid 1000 app && chown -R app:app /app
USER app

EXPOSE 8000

ENTRYPOINT ["docker/entrypoint.sh"]
