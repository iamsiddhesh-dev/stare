# 0001: run hydradb as a compose service with a named volume

status: accepted, 2026-12-13

## context
the graph must be hydradb, on a windows laptop. the image runs as uid 10001, ships no `/data`
directory and no curl, and refuses to start if the store directory does not exist.

## decision
- `infra/docker-compose.yml`, ports bound to 127.0.0.1 only, plaintext for local use.
- data in a named docker volume, not a windows bind mount: the store needs linux permissions and
  atomic file operations. a one-shot service creates the directories and sets ownership.
- the auth token lives in `.env`; `scripts/init_env.py` writes the file that compose mounts as a secret.
- the server's usage reporting is switched off.

## consequences
`make down` keeps the data; `docker compose -f infra/docker-compose.yml down -v` wipes it.
the deployment image (later) needs its own startup script, not this file.
