# one container for a small free instance: hydradb (graph, baked in) and the api.
# build from the repository root:  docker build -f infra/Dockerfile -t stare-api .

# the precomputed indexes, embedding model, case facts and graph store (scripts/pack_artifacts.py)
FROM python:3.12-slim-trixie AS artifacts
ARG ARTIFACTS_URL=https://github.com/iamsiddhesh-dev/stare/releases/download/artifacts-v1/stare-artifacts-v1.tar.gz
ARG ARTIFACTS_SHA256=9af5a6671589e504fea5e14d13db860386830bd1a9411df07db2567dde4b36cf
RUN python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], '/tmp/a.tar.gz')" "$ARTIFACTS_URL" \
    && echo "$ARTIFACTS_SHA256  /tmp/a.tar.gz" | sha256sum -c - \
    && mkdir /artifacts && tar -xzf /tmp/a.tar.gz -C /artifacts && rm /tmp/a.tar.gz

# server dependencies only (no dataset, spacy or model-training libraries), at the locked versions
FROM python:3.12-slim-trixie AS deps
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /usr/local/bin/uv
WORKDIR /build
COPY pyproject.toml uv.lock infra/requirements-server.txt ./
RUN uv export --frozen --no-dev --no-hashes --no-emit-project > lock.txt \
    && uv venv /venv \
    && uv pip install --python /venv/bin/python --compile-bytecode --no-cache \
       -r requirements-server.txt -c lock.txt

FROM ghcr.io/hydra-db/hydradb:0.5.0 AS hydradb

FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=hydradb /usr/local/bin/graph-node /usr/local/bin/graph-node
COPY --from=hydradb /lib/x86_64-linux-gnu/libgraphblas.so.7 /usr/local/lib/libgraphblas.so.7
RUN ldconfig && useradd --uid 10001 --create-home stare

COPY --from=deps /venv /venv
WORKDIR /app
COPY core core
COPY backend backend
COPY bench/__init__.py bench/metrics.py bench/config.yaml bench/
COPY bench/results/graph_build.json bench/results/
COPY infra/start.sh infra/hydradb.env infra/
COPY --from=artifacts /artifacts/data data
COPY --from=artifacts --chown=10001:10001 /artifacts/store /data/store
# the base image ships no compiled standard library: without this every cold start recompiles it
RUN mkdir -p /data/cache && chown -R 10001:10001 /data \
    && /venv/bin/python -m compileall -q /usr/local/lib/python3.12 core backend bench > /dev/null

ENV PATH=/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    STARE_STATE_DIR=/tmp/stare \
    STARE_LOW_MEMORY=1 \
    HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 \
    MALLOC_ARENA_MAX=2 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1
USER 10001
EXPOSE 10000
CMD ["bash", "infra/start.sh"]
