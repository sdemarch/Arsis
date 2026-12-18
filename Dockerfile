# Backend API image (Railway, or any container host).
# Built from the repository root: the app resolves its project root four levels
# above arsis/core/config.py, so the package is installed in editable mode from
# /app/backend; the PostgreSQL changelog sits at /app/database/changelog-pg.

# Liquibase and its Java runtime for the release step (scripts/release.sh).
FROM liquibase/liquibase:5.0.3 AS liquibase

FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    JAVA_HOME=/opt/java/openjdk \
    PATH=/opt/liquibase:/opt/java/openjdk/bin:$PATH

COPY --from=liquibase /opt/java/openjdk /opt/java/openjdk
COPY --from=liquibase /liquibase /opt/liquibase
# Liquibase 5 ships without JDBC drivers.
ADD --checksum=sha256:6e0e4cc2d8cae902084f8a2b18728b073a6fd9d1f87c9d8bff8f298c18185b93 \
    https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.13/postgresql-42.7.13.jar \
    /opt/liquibase/lib/postgresql-42.7.13.jar

WORKDIR /app

COPY backend/pyproject.toml backend/
COPY backend/src backend/src
RUN pip install -e backend

COPY database/changelog-pg database/changelog-pg
COPY scripts/liquibase_pg.py scripts/release.sh scripts/

RUN useradd --create-home --uid 1000 arsis \
    && chmod -R a+rX /opt/liquibase
USER arsis

ENV APP_ENV=staging \
    PORT=8000

EXPOSE 8000

# Migrations run in the release step (railway.json preDeployCommand), not here.
CMD ["sh", "-c", "exec uvicorn arsis.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
