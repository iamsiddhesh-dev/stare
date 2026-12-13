# 0007: rag uses 5 similar cases, their labels and excerpts, and 4 convention paragraphs

status: accepted, 2026-12-13

## context
rag has knobs: how many similar cases (k), whether to show the share of neighbours carrying
each article, how much of each neighbour to show, and the instruction that closes the context.
quota allows a small grid, so each configuration ran on the same seeded 50-case subset of the
200-case dev sample (`bench/dev_ids.json`, key `tune`). the full 200 ran only for the winner.
the same budget (about 6 configurations x 50 cases) is available to the graph system in p2.

## decision
grid, all logged in `bench/results/runs.jsonl` (micro / macro f1 in %, 50 tune cases):

| config | ecthr-b | ecthr-a | tokens per case |
|---|---|---|---|
| llm-only (reference) | 84.4 / 74.4 | 69.6 / 56.0 | 2,853 |
| k=3 | 82.6 / 61.5 | 67.2 / 55.2 | 3,727 |
| **k=5** | **85.2 / 71.2** | **75.9 / 60.4** | 3,957 |
| k=10 | 82.0 / 70.3 | 73.4 / 61.1 | 4,526 |
| k=10 + vote shares | 80.2 / 69.5 | 70.8 / 58.0 | 4,587 |
| k=10 + "do not copy article 6" instruction | 82.3 / 69.9 | 69.1 / 55.2 | 4,572 |
| k=20, 250-character excerpts | 84.1 / 62.0 | 72.3 / 57.6 | 5,030 |

k=5 is best on the primary metric (b micro) and on a micro. it is the default in
`bench/config.yaml`. the prompt itself (v1) was not changed: llm-only errors were spread
evenly across articles, so there was no systematic fault to fix.

## consequences
the first k=10 run showed the failure mode: the model added article 6 wrongly 8 times because
article 6 is alleged in ~60% of training cases, so almost every neighbour list contains it.
fewer neighbours dilute the prior less; an explicit warning did not help. with 50 cases the
confidence intervals are wide (about +-6 micro points), so the ranking among k=5, 10 and 20 is
suggestive, not proven; the 200-case run is the reported number. this is also the opening for
p2: aggregation that is not swamped by article 6.
