# Stare

**Stand by the source.** Find the legal provisions that apply to a matter, the version in force on the date that matters, and what changed since, with every answer traceable to its path and sources.

Built on [HydraDB](https://github.com/hydra-db/hydradb) and [SelfGraph](https://github.com/hydra-db/selfgraph). Work in progress.

## setup

needs [docker](https://docs.docker.com/get-docker/), [uv](https://docs.astral.sh/uv/) and, optionally, make
(on windows: `winget install ezwinports.make`). uv installs python 3.12 itself.

```
make setup   # python environment
make up      # start hydradb on 127.0.0.1 (writes a random token to .env)
make smoke   # check hydradb and selfgraph; safe to run repeatedly
make data    # download lexglue ecthr and the convention text into data/
make check   # lint, format check and tests
make down    # stop hydradb (data is kept in a docker volume)
```

without make:

```
uv sync
uv run python scripts/init_env.py
docker compose -f infra/docker-compose.yml up -d --wait
uv run python scripts/smoke_hydradb.py
uv run python scripts/smoke_selfgraph.py
uv run python scripts/fetch_data.py
```

## app

```
make graph ARGS=--offline   # the legal graph in hydradb, no api key
make index                  # indexes the retrievers read
make api                    # the api on http://127.0.0.1:8000
npm --prefix frontend ci
npm --prefix frontend run dev   # set VITE_API_URL=http://127.0.0.1:8000 in frontend/.env.local
```

the sample matter replays from the committed answers with no key. anything else needs
`GEMINI_API_KEY` in `.env` (free tier), or choose the graph-only result. without `VITE_API_URL` the
web app runs on sample data. the api is described in [`docs/api.md`](docs/api.md). stare is a
research tool, not legal advice.

## benchmark

the test subset (300 cases of the official lexglue ecthr test split, seed 42) is frozen in
[`bench/test_ids.json`](bench/test_ids.json), committed before any system was built.

## data

- [lexglue ecthr](https://huggingface.co/datasets/coastalcph/lex_glue), cc by 4.0
- [european convention on human rights](https://www.echr.coe.int/documents/d/echr/convention_ENG), official english text

## license

[mit](LICENSE)
