# 0013: the test runs happen once, in interleaved and logged chunks

status: accepted, 2026-12-14

## context
the final runs need about 600 calls on a free tier that stops at roughly 455 a day per quota.
a cut in the middle must not leave one system scored on more cases than the other, and it must
be visible afterwards that nothing was changed or rerun.

## decision
- `bench/final_run.py` runs the 300 frozen ids in file order in chunks of 25: chunk 1 of `rag`,
  chunk 1 of `graph_rag`, chunk 2 of `rag`, and so on. `bench/run.py --offset` is the only
  change to the harness; prompts, configs and scoring are untouched.
- it refuses to start unless `core/`, `bench/config.yaml`, `bench/metrics.py` and the test ids
  equal the freeze commit and the tree is committed.
- every attempt is a line in `bench/results/test_attempts.jsonl`, stopped ones included; every
  completed chunk is a run in `bench/results/runs.jsonl`. a completed chunk is never run again;
  an interrupted one resumes from the answer cache, so no answer is asked twice.
- `bench/test_report.py` (part of `make eval`) replays the cached answers offline and writes
  `bench/results/test.md`.

## a correction to the pre-registered prefix rule
the rule said: if quota runs out, report the largest prefix of `bench/test_ids.json` that both
systems completed, "a prefix is unbiased because the order is random". the ids are a seeded
random sample, but the file stores them **sorted** by position in the test split, so a partial
prefix would be the lowest positions, not a random subsample. the order was kept as
pre-registered. a full run of all 300 makes the point irrelevant; a partial one would have to
say this next to its case count.

## consequences
- a quota cut costs at most one chunk of difference between the systems.
- scores are only reported after the runs end; nothing is tuned against them.
