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

## deploy

the whole product runs on [render](https://render.com)'s free tier: the api and hydradb in one
512 mb container ([`infra/Dockerfile`](infra/Dockerfile)) and the web app as a static site, both
described in [`render.yaml`](render.yaml). the graph, indexes, embedding model and case facts are
built beforehand and published as a release asset the image build downloads, so the server never
builds anything.

1. in the render dashboard choose new > blueprint and pick this repository.
2. paste a free [gemini api key](https://aistudio.google.com/apikey) when asked for
   `GEMINI_API_KEY`, then apply.
3. if render gave either service a different address, set `STARE_CORS_ORIGINS` (on the api) and
   `VITE_API_URL` (on the web app) to match, and redeploy.
4. check it:

```
uv run python scripts/smoke_deploy.py https://stare-law-api.onrender.com --origin https://stare-law.onrender.com
```

a free instance sleeps after 15 idle minutes; the next analysis shows a "waking up" screen for the
minutes it takes to start again, and saved matters reset to the sample data. to keep it awake, add
a repository variable `KEEP_WARM_URL` with the api's address (settings > secrets and variables >
actions > variables): [`keep-warm.yml`](.github/workflows/keep-warm.yml) then pings it every five
minutes, which one free service's monthly hours cover.

why one container, and what it costs in memory and speed:
[`docs/adr/0020`](docs/adr/0020-one-free-container-with-a-baked-graph.md).

to try the same image on a laptop, with a 512 mb limit:

```
docker build -f infra/Dockerfile -t stare-api .
docker run --rm --memory=512m --cpus=0.1 -p 8000:10000 -e GEMINI_API_KEY stare-api
```

to rebuild the release asset after the graph or an index changes, load the graph, stop hydradb,
copy its store out of the container and run
[`scripts/pack_artifacts.py`](scripts/pack_artifacts.py); then update the address and checksum at
the top of the dockerfile.

## benchmark

the test subset (300 cases of the official lexglue ecthr test split, seed 42) is frozen in
[`bench/test_ids.json`](bench/test_ids.json), committed before any system was built.
final numbers, with confidence intervals: [`bench/results/test.md`](bench/results/test.md).

## data

- [lexglue ecthr](https://huggingface.co/datasets/coastalcph/lex_glue), cc by 4.0
- [european convention on human rights](https://www.echr.coe.int/documents/d/echr/convention_ENG), official english text

## license

[mit](LICENSE)
