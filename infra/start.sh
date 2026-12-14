#!/usr/bin/env bash
# start hydradb on loopback and the api on $PORT; exit if either dies so the host restarts us.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a
. infra/hydradb.env
set +a

# the token only guards a loopback port inside this container: a fresh one per boot is enough
export HYDRADB_TOKEN="${HYDRADB_TOKEN:-$(python -c 'import secrets; print(secrets.token_hex(24))')}"
export GRAPH_AUTH_TOKEN_FILE=/tmp/hydradb-token
(umask 077 && printf '%s\n' "$HYDRADB_TOKEN" > "$GRAPH_AUTH_TOKEN_FILE")

# info-level logs would drown the api's own on the host's log page
RUST_LOG="${RUST_LOG:-warn}" graph-node &
hydra=$!
uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-10000}" &
api=$!

trap 'kill -TERM "$hydra" "$api" 2>/dev/null || true' TERM INT
status=0
wait -n "$hydra" "$api" || status=$?
kill -TERM "$hydra" "$api" 2>/dev/null || true
wait || true
exit "$status"
