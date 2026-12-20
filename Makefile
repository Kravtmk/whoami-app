# Короткие команды для локальной работы и CI.
API := apps/api
PY  ?= python3

.PHONY: help venv lint fmt test up down logs migrate build

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  %-10s %s\n", $$1, $$2}'

venv: ## создать venv с зависимостями для разработки
	cd $(API) && $(PY) -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

lint: ## ruff: линтер и проверка форматирования
	cd $(API) && ruff check . && ruff format --check .

fmt: ## отформатировать код
	cd $(API) && ruff check --fix . && ruff format .

test: ## тесты API
	cd $(API) && pytest -q

build: ## собрать образы
	docker compose build

up: ## поднять всё локально
	docker compose up -d --build

down: ## остановить
	docker compose down

logs: ## логи api
	docker compose logs -f api

migrate: ## применить миграции
	docker compose run --rm migrate
