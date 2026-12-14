# one line per step; see the readme for the same commands without make
COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: setup up down smoke data freeze check index index-bge tune-retrieval eval eval-fresh graph graph-counts tune-graph asof api api-bundle demo-run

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

# replays the dev suite and the final test runs from the committed cache (no api key)
eval:
	uv run python -m bench.run --suite
	uv run python -m bench.test_report

# same runs, but re-calls the model (needs GEMINI_API_KEY; about 6.5 s per call on the free tier)
eval-fresh:
	uv run python -m bench.run --suite --fresh

# builds the legal graph in hydradb through selfgraph (idempotent: rerun changes no counts).
# convention extraction replays from bench/cache_build; add ARGS=--offline to forbid api calls
graph:
	uv run python -m core.graph.build $(ARGS)

graph-counts:
	uv run python -m core.graph.build --counts

# llm-free tuning and ablation of the graph scoring on the 1,000 dev cases (needs make graph)
tune-graph:
	uv run python scripts/tune_graph.py

# our own supplementary as-of check (graph vs rag, same model); replays from bench/cache_asof
asof:
	uv run python bench/asof/run_asof.py --offline

# the http api on :8000 (needs make up, make graph, make index)
api:
	uv run uvicorn backend.app.main:app --port 8000

# the training cases' facts as one small sqlite file, so a server needs no dataset library
api-bundle:
	uv run python scripts/build_api_bundle.py

# records the sample matter's analysis and its two model answers (2 calls if not cached)
demo-run:
	uv run python scripts/seed_demo.py
