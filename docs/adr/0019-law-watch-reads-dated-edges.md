# 0019. Law Watch reads the dated edges, not the database diff

Date: 2026-12-14. Status: accepted.

## Context
SelfGraph's `diff(since, until)` lists what changed in the database between two recording times.
The whole timeline was recorded on the day the graph was built, so it says nothing about when the
law changed.

## Decision
Law Watch and the in-force panel read the `HAS_VALUE` relations of the dated rules with one Cypher
query: each carries `event_time` (the day the value started) and, once superseded,
`invalidated_at`. The change log is those events, each with the Protocol article that made it.

## Consequences
- Dates come from the graph, so a corrected timeline changes the UI with no code change.
- The wording of each change is written in `backend/app/rules.py`; a new rule needs a line there.
