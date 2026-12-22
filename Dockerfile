FROM python:3.13-slim

ARG APP_UID=1000
ARG APP_GID=1000

ENV WIKI_PRODUCTION=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Wszystkie dane (baza, pliki, .env) są w /app/instance, które compose montuje jako wolumen.
RUN chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /app/instance \
    && groupadd --gid "$APP_GID" appuser \
    && useradd --uid "$APP_UID" --gid "$APP_GID" --create-home --shell /usr/sbin/nologin appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
# Bez --access-logfile: adres konektora claude.ai zawiera sekret i trafiałby do logów.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-2} --threads ${GUNICORN_THREADS:-8} --timeout ${GUNICORN_TIMEOUT:-120} 'wiki:create_app()'"]
