# 0006: one facts budget of 16,000 characters for every system

status: accepted, 2026-12-13

## context
case facts are long: median 7,570 characters on dev, 90th percentile 22,900 (about 1,900 and
5,700 tokens). a fair comparison needs every system to see exactly the same text, and the free
tier caps tokens per minute (250k) as well as calls.

## decision
`facts_max_chars: 16000` in `bench/config.yaml` (about 4,000 tokens at ~4 characters per
token). `truncate_facts` keeps whole paragraphs from the start and cuts the one that crosses the
budget, marking it `[...]`. characters, not tokens, so it needs no tokenizer and is identical
everywhere. retrieval queries use the same truncated text, so no system peeks past the budget.

## consequences
about 80% of cases fit entirely; long cases lose their last paragraphs, which in ecthr facts
are usually the domestic proceedings and the relevant law, not the events. at 10 calls a minute
a 4k-token prompt plus context stays well under the per-minute token cap.
