# Raccourcis de développement (TS-010). `make` ou `make help` liste les cibles.
# Les commandes sont celles de la CI (ci-backend, ci-dashboard), lancées depuis le même dossier.
# Aucune cible ne supprime de données : `down` arrête les conteneurs sans effacer les volumes.

SHELL := bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help

UV := uv run --frozen
PNPM := pnpm
# Version unique de pre-commit, partagée avec le hook .githooks/pre-commit.
PRE_COMMIT_VERSION := $(strip $(file < .githooks/pre-commit-version))
PRE_COMMIT := uvx --from pre-commit==$(PRE_COMMIT_VERSION) pre-commit
COMPOSE := docker compose --profile core

export COREPACK_ENABLE_DOWNLOAD_PROMPT := 0

.PHONY: help setup hooks lint format typecheck test test-backend test-dashboard build \
	pre-commit ci up down audit e2e

help: ## Affiche cette aide
	@echo "Cibles disponibles :"
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Installe les dépendances (uv, pnpm) et active les hooks Git
	@echo "==> Backend : uv sync"
	cd backend && uv sync --frozen
	@echo "==> Dashboard : pnpm install"
	$(PNPM) install --frozen-lockfile
	@$(MAKE) --no-print-directory hooks

hooks: ## Active les hooks versionnés (.githooks) et prépare les environnements pre-commit
	@echo "==> Hooks Git : core.hooksPath = .githooks (pre-commit, pre-push)"
	git config core.hooksPath .githooks
	$(PRE_COMMIT) install-hooks

lint: ## Lint et format en lecture seule (ruff, eslint, prettier)
	@echo "==> Backend : ruff check + ruff format --check"
	cd backend && $(UV) ruff check . && $(UV) ruff format --check .
	@echo "==> Dashboard : eslint + prettier --check"
	$(PNPM) lint
	$(PNPM) format:check

format: ## Corrige le format (ruff format, ruff check --fix, prettier --write)
	@echo "==> Backend : ruff format + ruff check --fix"
	cd backend && $(UV) ruff format . && $(UV) ruff check --fix .
	@echo "==> Dashboard : prettier --write"
	$(PNPM) -C apps/dashboard format

typecheck: ## Typage (mypy strict, tsc)
	@echo "==> Backend : mypy"
	cd backend && $(UV) mypy src tests
	@echo "==> Dashboard : tsc"
	$(PNPM) typecheck

test: test-backend test-dashboard ## Tests backend et dashboard

test-backend: ## Tests backend et couverture (pytest --cov)
	@echo "==> Backend : pytest"
	cd backend && $(UV) pytest --cov --cov-report=term-missing

test-dashboard: ## Tests dashboard (vitest)
	@echo "==> Dashboard : vitest"
	$(PNPM) test

build: ## Build du dashboard (next build)
	@echo "==> Dashboard : build"
	$(PNPM) build

pre-commit: ## Lance tous les hooks pre-commit sur tous les fichiers
	$(PRE_COMMIT) run --all-files

ci: pre-commit lint typecheck test build ## Enchaîne les vérifications de la CI en local

up: ## Reconstruit les images si le code a changé, puis démarre la stack Compose (profil core)
	$(COMPOSE) up -d --build --wait

down: ## Arrête la stack Compose (profil core), volumes conservés
	$(COMPOSE) down

# CHECKPOINT est lu dans l'environnement, jamais recopié dans la commande.
audit: ## Vérifie la chaîne d'audit de la stack démarrée (CHECKPOINT=numéro:hash, facultatif)
	$(COMPOSE) exec -T api aicos-audit-verify $${CHECKPOINT:+--checkpoint "$$CHECKPOINT"}

e2e: ## Smoke E2E Playwright (Chromium) contre la stack core déjà démarrée (`make up`)
	@echo "==> E2E : Playwright (stack core sur 127.0.0.1:3000 et :8000)"
	$(PNPM) -C apps/e2e exec playwright install chromium
	$(PNPM) -C apps/e2e e2e
