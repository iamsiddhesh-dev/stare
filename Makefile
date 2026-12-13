# one line per step; see the readme for the same commands without make
COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: setup up down smoke data freeze check index index-bge tune-retrieval eval eval-fresh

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

# articles, training labels, tf-idf: all that make eval needs (a few minutes)
index:
	uv run python -m core.embed

# bge vectors of sampled training paragraphs (about 85 min); only for make tune-retrieval
index-bge:
	uv run python -m core.embed --train-embeddings

tune-retrieval:
	uv run python scripts/tune_retrieval.py

# replays every run in bench/config.yaml eval_suite from the committed cache (no api key)
eval:
	uv run python -m bench.run --suite

# same runs, but re-calls the model (needs GEMINI_API_KEY; about 6.5 s per call on the free tier)
eval-fresh:
	uv run python -m bench.run --suite --fresh
