# Makefile do Credito-CIAP.
# Uso: make <alvo>   |   make help

SHELL := powershell -NoProfile -ExecutionPolicy Bypass -Command
.DEFAULT_GOAL := help

# Servicos com codigo proprio (os demais ainda sao scaffold).
SERVICOS := api-gateway auth-service companies-service processing-worker ingestion-service sped-service credit-service

.PHONY: help up down build logs logs-servico test test-local lint format typecheck check \
        migrate seed fixture-dataset clean hooks-install frontend-install frontend-build \
        frontend-lint frontend-test ci

help: ## Mostra esta ajuda
	@Write-Host ""
	@Write-Host "Credito-CIAP - alvos disponiveis:" -ForegroundColor Cyan
	@Write-Host ""
	@Get-ChildItem Makefile | Select-String -Pattern '^[a-zA-Z_-]+:.*?## .*$$' | ForEach-Object {
		Write-Host ("  {0,-18} {1}" -f $$_.Matches[0].Groups[1].Value, $$_.Matches[0].Groups[2].Value)
	}
	@Write-Host ""

up: ## Sobe o stack completo (build + up -d)
	docker compose up -d --build

down: ## Derruba o stack
	docker compose down

build: ## Constroi as imagens
	docker compose build

logs: ## Acompanha os logs de todos os servicos
	docker compose logs -f

logs-servico: ## Acompanha os logs de um servico (make logs-servico SERVICE=credit-service)
	docker compose logs -f $(SERVICE)

test: ## Roda os testes de todos os servicos (docker)
	docker compose run --rm api-gateway pytest -q
	docker compose run --rm auth-service pytest -q
	docker compose run --rm companies-service pytest -q
	docker compose run --rm processing-worker pytest -q
	docker compose run --rm ingestion-service pytest -q
	docker compose run --rm sped-service pytest -q
	docker compose run --rm credit-service pytest -q

test-local: ## Roda os testes com o Python local (sem Docker)
	@foreach ($$servico in @($(SERVICOS))) {
		Write-Host "--- $$servico ---" -ForegroundColor Cyan
		Push-Location services/$$servico
		$$env:PYTHONPATH = ".;..\..\shared\contracts"
		python -m pytest
		Pop-Location
	}

lint: ## Lint (ruff) dos microsservicos
	@foreach ($$servico in @($(SERVICOS))) {
		Write-Host "--- $$servico ---" -ForegroundColor Cyan
		Push-Location services/$$servico
		python -m ruff check .
		Pop-Location
	}

format: ## Formata o codigo (ruff format)
	@foreach ($$servico in @($(SERVICOS))) {
		Push-Location services/$$servico
		python -m ruff format .
		Pop-Location
	}

typecheck: ## Tipos (mypy strict) dos microsservicos
	@foreach ($$servico in @($(SERVICOS))) {
		Write-Host "--- $$servico ---" -ForegroundColor Cyan
		Push-Location services/$$servico
		$$env:PYTHONPATH = ".;..\..\shared\contracts"
		python -m mypy domain application core interfaces infrastructure
		Pop-Location
	}

check: lint typecheck test-local ## Lint + tipos + testes

ci: ## Etapas do CI (lint + tipos + testes + frontend)
	@foreach ($$servico in @($(SERVICOS))) {
		Push-Location services/$$servico
		python -m ruff check .
		python -m ruff format --check .
		python -m pytest
		Pop-Location
	}
	Push-Location frontend
	npm run lint
	npm run format:check
	npm run build
	Pop-Location

migrate: ## Aplica as migrations de um servico (make migrate SERVICE=companies-service)
	docker compose run --rm $(SERVICE) alembic upgrade head

seed: ## Popula o ambiente com dados de teste
	docker compose run --rm companies-service python -m scripts.seed

fixture-dataset: ## Gera massa sintetica de SPED/XML para carga
	docker compose run --rm processing-worker python -m scripts.gerar_massa --empresas 400 --meses 60

clean: ## Remove containers, volumes e artefatos locais
	docker compose down -v
	Remove-Item -Recurse -Force frontend/node_modules -ErrorAction SilentlyContinue
	Get-ChildItem -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

hooks-install: ## Instala os hooks git de pre-commit
	Copy-Item .opencode/hooks/pre-commit.ps1 .git/hooks/pre-commit.ps1 -Force
	Copy-Item .opencode/hooks/pre-commit.ps1 .git/hooks/pre-commit -Force
	Write-Host "Hooks instalados em .git/hooks/" -ForegroundColor Green

frontend-install: ## Instala as dependencias do frontend
	Set-Location frontend; npm ci

frontend-build: ## Build de producao do frontend
	Set-Location frontend; npm run build

frontend-lint: ## Lint do frontend (eslint + prettier)
	Set-Location frontend; npm run lint; npm run format:check

frontend-test: ## Testes do frontend
	Set-Location frontend; npm run test:ci
