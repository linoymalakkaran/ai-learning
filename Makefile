.PHONY: help install lint format type test test-report eval ingest run docker-build docker-up docker-test

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-15s %s\n", $$1, $$2}'

install: ## install dev deps into active venv
	pip install -e ".[dev]"

lint: ## ruff lint
	ruff check .

format: ## ruff format
	ruff format .

type: ## mypy strict
	mypy app cli

test: ## run all tests in deterministic mode
	pytest

test-report: ## run tests and write HTML + coverage reports under reports/
	pytest --html=reports/pytest-report.html --self-contained-html --cov=app --cov-report=html:reports/coverage --cov-report=term-missing

eval: ## run eval fixtures
	python -m eval.run_eval

ingest: ## build the index locally
	python -m cli.ingest "docs/A Quick Algebra Review.pdf"

run: ## run the API locally
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

docker-build: ## build docker image
	docker compose build

docker-up: ## run api in docker
	docker compose up api

docker-test: ## run tests in docker
	docker compose run --rm api pytest
