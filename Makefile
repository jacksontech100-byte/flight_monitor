.PHONY: help install migrate create-admin run worker scheduler \
        up down logs build rebuild docker-create-admin

# Carrega variáveis do .env para os alvos locais (se existir).
ifneq (,$(wildcard .env))
include .env
export
endif

help: ## Lista os alvos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Local (sem Docker) ──────────────────────────────────────────────
install: ## Instala as dependências Python
	pip install -r requirements.txt

migrate: ## Aplica as migrations (alembic upgrade head)
	alembic upgrade head

create-admin: ## Cria/promove o usuário admin a partir do .env (ADMIN_EMAIL/ADMIN_PASSWORD)
	python -m scripts.create_admin

run: ## Sobe a API local (uvicorn) com reload
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

worker: ## Sobe o worker taskiq local
	taskiq worker app.workers.tasks:broker --workers 1

scheduler: ## Sobe o scheduler taskiq local
	taskiq scheduler app.workers.tasks:scheduler

# ── Docker ──────────────────────────────────────────────────────────
build: ## Builda as imagens do docker compose
	docker compose build

up: ## Sobe toda a stack (migrations + seed do admin rodam no entrypoint do api)
	docker compose up -d

down: ## Derruba a stack
	docker compose down

logs: ## Acompanha os logs da stack
	docker compose logs -f

rebuild: ## Rebuilda sem cache e sobe a stack
	docker compose build --no-cache && docker compose up -d

docker-create-admin: ## Roda o seed do admin dentro do container api já em execução
	docker compose exec api python -m scripts.create_admin
