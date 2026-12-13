# one line per step; see the readme for the same commands without make
COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: setup up down smoke data freeze check

setup:
	uv sync

up:
	uv run python scripts/init_env.py
	$(COMPOSE) up -d --wait

down:
	$(COMPOSE) down

smoke:
	uv run python scripts/smoke_hydradb.py
	uv run python scripts/smoke_selfgraph.py

data:
	uv run python scripts/fetch_data.py

freeze:
	uv run python bench/freeze_test_ids.py

check:
	uv run ruff check
	uv run ruff format --check
	uv run pytest
