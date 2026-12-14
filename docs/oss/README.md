# upstream notes

friction met while building, checked against upstream on 14 december 2026
(`hydra-db/selfgraph` `76402e5`, `hydra-db/hydradb` `1b69fb6`, server image 0.5.0).

## to file
- [hydradb-relationship-property-map-timeout.md](hydradb-relationship-property-map-timeout.md):
  a property map on a relationship pattern times out where `WHERE` does not.
  repro: [repro/hydradb_edge_count.py](repro/hydradb_edge_count.py).
- [pr-description.md](pr-description.md): a one-bullet doc warning for the same, on a branch of
  the fork. both repositories are issue-first: a pull request needs an issue a maintainer has
  `/approved`, opened by the issue's author or an assignee.

## checked and not filed
| candidate | why not |
|---|---|
| selfgraph `entities.create` raises on rerun | documented in `docs/inserting.md`: `create` fails on an existing id, use the facts upsert path for retryable writes. `insert.facts` and `content.upsert_facts` ran three times with one version per relation |
| selfgraph stores typed relations as `RELATES` + `etype` | documented in `docs/backends.md` with a query example; the misleading warnings were fixed in selfgraph#977 |
| hydradb unwind cap, auto-commit, duplicate edges on plain `CREATE` | all documented in `USING-HYDRADB.md`; the one inaccuracy there is already hydradb#362 |
| selfgraph#1262, contributor install misses kuzu | confirmed by a collaborator there; open pull request selfgraph#1380 closes it |
| rerunning `relations.create` of a retired relation adds a revision each time | documented: creating it again reasserts it as the next revision |

## running the repro
it writes 30,000 edges, so use a separate compose project with its own volume and remove it
after. stop the project's own node first (same port).

```
docker compose -p repro -f infra/docker-compose.yml --env-file .env up -d --wait
HYDRADB_TOKEN=<value from .env> uv run python docs/oss/repro/hydradb_edge_count.py
docker compose -p repro -f infra/docker-compose.yml down -v
```
