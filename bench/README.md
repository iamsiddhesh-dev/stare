# bench: the reproducible evaluation harness

Every number Stare reports comes from here. Two rules: tune only on dev, and anyone can rerun
every number offline from the committed cache.

## Reproduce the dev numbers (no API key)

```
make setup        # python 3.12 env via uv
make data         # LexGLUE ECtHR (pinned revision) + the Convention text
make index        # Convention chunks (bge-small), training labels, TF-IDF index (minutes)
make eval         # replays the dev suite and the test runs -> results/dev.md, results/test.md
```

The graph rows also need the graph in HydraDB (no API key: the Convention extraction replays
from `bench/cache_build/`):

```
make up                    # HydraDB 0.5.0 in Docker
make graph ARGS=--offline  # SelfGraph -> HydraDB, about 5 minutes, idempotent
make tune-graph            # optional: the LLM-free graph tuning and ablation (about 9 minutes)
```

`make index-bge` (about 85 minutes on a 4-core laptop) adds the bge vectors of training
paragraphs; only `make tune-retrieval`, the retriever comparison, needs them.

`make eval` makes no network calls to an LLM: every prompt is rebuilt from code and data,
hashed, and looked up in `bench/cache/`. A missing entry is an error, not a silent API call.
`make eval-fresh` re-calls the model for the same runs (needs a free `GEMINI_API_KEY`).

## The test runs

`bench/results/test.md` holds the final numbers. The frozen systems ran once on the frozen test
ids, in alternating chunks of 25 (`docs/adr/0013`):

```
uv run python -m bench.final_run                      # rag and graph_rag (needs GEMINI_API_KEY)
uv run python -m bench.final_run --systems llm_only
uv run python -m bench.test_report                    # offline: cache + HydraDB -> test.md
```

A logged chunk is never run again, so on this repository the first two commands do nothing for
the completed systems.

## What is where

| path | what |
|---|---|
| `config.yaml` | pinned model, fact budget, paid prices (with source), dev sample, system defaults, the eval suite |
| `dev_ids.json` | the fixed 200-case dev sample (seed 42) and its 50-case tuning subset |
| `test_ids.json` | the 300 frozen test ids (P0). Not used before the final runs |
| `metrics.py` | micro/macro F1 exactly as the official LexGLUE scorer, bootstrap CI, paired bootstrap |
| `run.py` | runs one system on a split; logs to `results/runs.jsonl` and `results/preds/` |
| `cache/` | one JSON per LLM answer, keyed by sha256(model + messages + params). Committed |
| `results/runs.jsonl` | one line per real run: config, git sha, scores + CI, tokens, cost, latency. Append-only |
| `results/retrieval_tuning.json` | LLM-free label-voting grid used to pick the RAG retriever and k |
| `results/dev.md`, `results/test.md` | the tables `make eval` regenerates |
| `final_run.py`, `results/test_attempts.jsonl` | the test-run driver and a line for every attempt, stopped ones included |
| `cache_build/` | the cached LLM answers of the graph build (Convention extraction, `gemini-3.1-flash-lite`) |
| `results/graph_build.json` | graph build log: extraction calls and tokens, timings, node and edge counts |
| `results/graph_tuning.json`, `results/graph_ablation.md` | LLM-free graph tuning grid and ablation table |

## How a run works

1. Facts are cut to the same budget for every system (`facts_max_chars`, whole paragraphs
   first).
2. The system builds its context block (none for `llm_only`; similar training cases with their
   labels plus Convention paragraphs for `rag`; for `graph`, candidate articles from a HydraDB
traversal, each with its path, plus the same 5 similar cases as `rag`).
3. One call to the pinned model (`gemini-3.5-flash-lite`, temperature 0, JSON mode) predicts
   both tasks: `alleged` (ECtHR-B) and `violated` (ECtHR-A, forced to be a subset of alleged).
4. Scores use the LexGLUE convention: an extra "no label" column, `zero_division=0`.

Latency is the wall time of the API call only (rate-limit sleeps excluded); for a cache hit
the latency recorded when the answer was first fetched is reported. Cost is tokens times the
published paid price; the actual cost on the free tier is $0.

## Honesty rules

- Tuning (prompt, k, retriever) happens on dev only and every configuration tried is a line in
  `results/runs.jsonl`, including the bad ones.
- `run.py --split test` refuses to run without `--final`; final runs are logged with
  `"final": true`. Each final system runs on the test ids once.
- Proxy runs on another Gemini model (prompt exploration, `gemini-3.1-flash-lite`) write to
  `bench/cache_proxy/` (committed, logged in `runs.jsonl` with their model) and are never
  reported as benchmark numbers. Debug runs with Groq write to `bench/cache_debug/` (gitignored) and are never
  reported.

Data: LexGLUE ECtHR (CC BY 4.0), `coastalcph/lex_glue`. Cached answers contain model output
only, not the case text.
