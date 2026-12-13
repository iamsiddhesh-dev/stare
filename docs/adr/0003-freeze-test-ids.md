# 0003: freeze the test subset before building any system

status: accepted, 2026-12-13

## context
we can only afford 300 of the 1,000 official test cases on a free llm tier. choosing them after
seeing results would be cherry-picking.

## decision
`bench/freeze_test_ids.py` samples 300 positions with seed 42 and commits `bench/test_ids.json`
with the dataset revision and a hash of the test facts. the script checks an existing file and
never overwrites it. tasks a and b use the same cases.

## consequences
all tuning happens on the dev split. a new dataset revision would fail the check instead of
silently changing the benchmark.
