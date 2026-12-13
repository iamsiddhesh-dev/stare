# 0002: only write to hydradb with shapes that are safe to re-run

status: accepted, 2026-12-13

## context
hydradb supports a subset of opencypher. a lone `CREATE` of an edge duplicates it on every run,
which silently inflates every count. the graph build must be safe to run twice.

## decision
| need | shape |
|---|---|
| one edge | `MERGE (a:L {id: 1})-[:R]->(b:L {id: 2})` |
| node batch | `UNWIND $rows AS row MERGE (n {id: row.id}) SET n:L, n.name = row.name` |
| edge batch | `UNWIND $rows AS row CREATE (a {id: row.src})-[:R]->(b {id: row.dst})` |
| edge batch with properties | `UNWIND $rows AS row MATCH (a:L {id: row.f}), (b:L {id: row.t}) MERGE (a)-[r:R {id: row.id}]->(b) SET r.weight = row.weight` |

batches are at most 1000 rows. the edge batch `CREATE` is the one exception to "never `CREATE` an
edge": inside `UNWIND` the server deduplicates on source, destination and type.

## consequences
node ids are integers chosen by us, so every loader derives them deterministically.
labels are written before edges, so no run can leave unlabelled nodes behind.
