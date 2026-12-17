# Backend API image (Railway, or any container host).
# Built from the repository root: the app resolves its project root four levels
# above arsis/core/config.py, so the package is installed in editable mode from
# /app/backend and the changelog sits at /app/database/changelog.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY backend/pyproject.toml backend/
COPY backend/src backend/src
RUN pip install -e backend

COPY database/changelog database/changelog

RUN useradd --create-home --uid 1000 arsis \
    && mkdir -p /app/data \
    && chown arsis:arsis /app/data
USER arsis

ENV APP_ENV=staging \
    ARSIS_DATA_DIR=/app/data \
    PORT=8000

EXPOSE 8000

# Interim, until the backend reads DATABASE_URL (step 4 of PIANO_DB_MULTITENANT):
# the SQLite database lives in the container and is rebuilt from the changelog on
# every start. Then migrations move to a separate release step (Liquibase).
CMD ["sh", "-c", "arsis-migrate && exec uvicorn arsis.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
