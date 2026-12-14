<!-- issue draft for hydra-db/hydradb, bug report template. title: the line below. -->
<!-- title: Relationship property map in MATCH times out where the same filter in WHERE does not -->

## What happened

These two queries return the same rows:

```cypher
MATCH (a:ReproNode)-[r:REPRO_LINK {kind: 'common'}]->(b) WHERE r.current = true RETURN count(*) AS n
MATCH (a:ReproNode)-[r:REPRO_LINK]->(b) WHERE r.kind = 'common' AND r.current = true RETURN count(*) AS n
```

The first gets much slower as more relationships match, and then fails:

```
Neo.ClientError.Transaction.Terminated:
cypher_relationship_property_index_edge_read exceeded query timeout after 29999 ms; limit is 29999 ms
```

Measured on one node with a local store (first run; the second run was within a second of it):

| edges | matching `kind` | `WHERE` | property map |
|------:|----------------:|--------:|-------------:|
| 2,000 | 1,000 | 0.3 s | 0.3 s |
| 5,000 | 2,500 | 1.0 s | 0.9 s |
| 10,000 | 5,000 | 1.9 s | 3.6 s |
| 20,000 | 10,000 | 3.7 s | 20.9 s |
| 30,000 | 15,000 | 6.0 s | over 30 s |

`LIMIT 10` does not help the property map: at 30,000 edges it still times out, while the `WHERE`
form returns its 10 rows in 6.4 s. When only a few edges match (30 of 30,000) both forms return
at once, so the property index itself works well for selective values.

## What you expected

The property map to cost no more than the equivalent `WHERE`, and `LIMIT` to stop it early.

## Steps to reproduce

The script needs only the `neo4j` Python driver. It loads its own `ReproNode` / `REPRO_LINK`
data (600 bytes of text on each edge) and times both forms at each size:

<!-- attach or paste docs/oss/repro/hydradb_edge_count.py -->

1. Start a throwaway `ghcr.io/hydra-db/hydradb:0.5.0` node.
2. `pip install neo4j`
3. `HYDRADB_URI=bolt://127.0.0.1:7687 HYDRADB_TOKEN=<token> python hydradb_edge_count.py`

## Environment

- HydraDB version: image `ghcr.io/hydra-db/hydradb:0.5.0` (build commit `58390740`). At `main`
  `1b69fb6` I see no change under `src/shard` since `v0.5.0`, but I did not build and run `main`.
- Deployment: docker, one node (Docker Desktop on Windows 10, VM with 3 CPUs and 4 GB)
- `CLOUD_PROVIDER`: local
- Client: Bolt, neo4j Python driver 6.4.1

## Logs

The node logs the same error for the failing query. Smaller queries also log
`query plan warrants attention` with `access_path: FullEdgeScan`.

## Where this came up

On an application graph of 9,338 nodes and 24,536 relationships, counting one relationship type
through a property (13,165 matches) took about 14 s with `WHERE` and passed the 30 s limit with
the property map.

SelfGraph's HydraDB store sends this shape as an index seek with a `LIMIT`
(`match_edges` in `src/selfgraph/stores/hydradb.py`). I read that in the code; I did not
reproduce the timeout through SelfGraph.

## Notes

In `src/shard/query.rs`, the property map is answered from the relationship property index, and
`relationships_for_edge_encoded_property_at` then scans a prefix and reads records again for each
endpoint pair. The checkpoint in the error is from that path. This is a guess at the cause, not
something I profiled.
