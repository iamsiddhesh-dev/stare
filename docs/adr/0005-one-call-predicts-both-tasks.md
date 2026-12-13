# 0005: one llm call predicts both ecthr tasks

status: accepted, 2026-12-13

## context
ecthr-b asks which articles the applicant alleged; ecthr-a asks which the court found violated.
both share the same facts. the free gemini tier gives about 500 calls a day per model. separate
calls would be 200 dev cases x 2 tasks x every system and config, which does not fit, and the
300-case test runs in p4 would need twice the quota.

## decision
the shared prompt (`core/prompts.py`) asks for `{"alleged": [...], "violated": [...]}` in one
json answer. `violated` is forced to be a subset of `alleged` (true by definition of the tasks).
every system uses this prompt, so the trade-off is the same for all of them.

## consequences
half the calls and tokens. the two predictions are coupled: an article missed in `alleged` can
never appear in `violated`, which is also how the court works. published single-task numbers
(e.g. chatgpt zero-shot) are not strictly comparable, which they already were not (different
model and sample). `run.py --task` is kept for the interface but both tasks are always scored.
