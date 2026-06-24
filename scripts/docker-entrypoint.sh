#!/bin/sh
# Entrypoint dos containers. Quando RUN_MIGRATIONS=1 (somente no serviço `api`),
# aplica as migrations e cria/promove o usuário admin a partir do .env antes de
# subir o processo. Worker e scheduler não disparam isso (evita corrida nas
# migrations e seed duplicado).
set -e

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
    echo "[entrypoint] Aplicando migrations (alembic upgrade head)..."
    alembic upgrade head

    echo "[entrypoint] Seed do usuário admin..."
    # Não derruba o boot caso ADMIN_EMAIL/ADMIN_PASSWORD não estejam definidos.
    python -m scripts.create_admin || echo "[entrypoint] Seed do admin ignorado."
fi

exec "$@"
