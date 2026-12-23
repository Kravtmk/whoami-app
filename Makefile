# Короткие команды для локальной работы и CI.
API := apps/api
BOT := apps/bot
WEB := apps/web
PY  ?= python3

.PHONY: help venv lint fmt test up up-bot down logs migrate build

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-10s %s\n", $$1, $$2}'

venv: ## создать venv с зависимостями для разработки (свой для api и bot)
	cd $(API) && $(PY) -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
	cd $(BOT) && $(PY) -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
	cd $(WEB) && npm ci

lint: ## ruff: линтер и проверка форматирования
	cd $(API) && ruff check . && ruff format --check .
	cd $(BOT) && ruff check . && ruff format --check .
	cd $(WEB) && npm run lint

fmt: ## отформатировать код
	cd $(API) && ruff check --fix . && ruff format .

test: ## тесты api, bot и web
	cd $(API) && .venv/bin/pytest -q
	cd $(BOT) && .venv/bin/pytest -q
	cd $(WEB) && npm test

build: ## собрать образы
	docker compose build

up: ## поднять api и базу
	docker compose up -d --build

up-bot: ## поднять всё вместе с ботом
	docker compose --profile bot up -d --build

down: ## остановить
	docker compose down

logs: ## логи api
	docker compose logs -f api

migrate: ## применить миграции
	docker compose run --rm migrate
