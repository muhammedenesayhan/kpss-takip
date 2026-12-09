# 7/24 Bulut ve VPS Dağıtımı İçin Docker İmajı (PostgreSQL + Alembic uyumlu)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Istanbul \
    PORT=8000 \
    APP_ENV=production \
    KPSS_DATA_DIR=/app/data

RUN apt-get update && apt-get install -y --no-install-recommends \
    tzdata ca-certificates curl postgresql-client \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY config ./config
COPY scripts ./scripts
COPY cli.py .

RUN mkdir -p /app/data /app/backups && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=10s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:${PORT}/healthz || exit 1

CMD ["python", "cli.py", "--serve"]
