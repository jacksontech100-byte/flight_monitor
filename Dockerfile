# ==========================================
# BASE (Dependências comuns em Python)
# ==========================================
FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Instala as libs Python (inclusive a lib playwright, necessária para os imports funcionarem)
RUN pip install --no-cache-dir -r requirements.txt

# Cria usuário não-root
RUN useradd -m -d /app appuser && \
    chown -R appuser:appuser /app

COPY --chown=appuser:appuser . .

# ==========================================
# API & SCHEDULER (Sem navegadores)
# ==========================================
FROM base AS api
USER appuser
EXPOSE 8000
# Entrypoint aplica migrations + seed do admin quando RUN_MIGRATIONS=1
# (definido apenas no serviço `api` do compose). Roda antes do CMD.
ENTRYPOINT ["sh", "scripts/docker-entrypoint.sh"]
# O CMD aqui é um default genérico, pois o docker-compose injeta o comando específico.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ==========================================
# WORKER (Com Playwright + Chromium instalados no S.O.)
# ==========================================
FROM base AS worker
USER root

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Instala apenas o Chromium e suas dependências de sistema (librarias C, dependências Debian, etc)
RUN playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /ms-playwright/firefox* /ms-playwright/webkit* \
    && chown -R appuser:appuser /ms-playwright

USER appuser
CMD ["taskiq", "worker", "app.workers.tasks:broker", "--workers", "1"]
