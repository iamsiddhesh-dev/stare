# 0009: graph scoring is chosen llm-free on dev, then frozen before any llm run

status: accepted, 2026-12-13

## context
the free gemini quota left before the deadline is about 811 calls, and the final test runs
need 600 (rag 300 + graph 300). so p2 could spend at most about 200 calls, enough for one llm
configuration on the 200-case dev sample. rag got about 6 configurations x 50 cases in p1. the
graph's knobs (how many seed cases, how sharply to weight them by similarity, how strongly to
correct for an article's base rate, whether concepts, co-allegation and the article 14 rule
help) therefore had to be chosen with no llm at all.

## decision
- tune the scoring as a classifier on its own (`graph_vote`: predict every candidate with
  score >= 1), the graph's counterpart of p1's knn vote, on dev cases only.
- choose on the 800 dev cases outside the 200-case llm sample (`bench/dev_ids.json`), by
  ecthr-b micro-f1, so the 200 cases the llm runs on play no part in the choice. 441
  configurations in 3 stages (precedent route; concept / co-allegation / rule; task-a
  threshold), about 2 minutes, because hydradb paths are fetched once per case and cached.
- frozen: 50 seeds, weight = similarity^4, base-rate exponent 0.25, threshold 0.5, concept
  bonus 0.1 x log(lift), no co-allegation boost, no hold-back rule (the article 14 rule is
  still shown to the llm as a path). recorded in `bench/config.yaml` and committed before the
  first llm call of the graph system.

results (`bench/results/graph_ablation.md`, all 1,000 dev cases, micro / macro f1 %):

| variant | ecthr-b | ecthr-a |
|---|---|---|
| knn vote (p1) | 73.5 / 67.8 | 66.5 / 64.0 |
| precedent only, no base-rate correction | 74.7 / 68.6 | 66.5 / 62.9 |
| + base-rate correction | 75.5 / 71.3 | 67.8 / 64.4 |
| + concepts (frozen) | 75.8 / 71.7 | 67.9 / 64.5 |
| + co-allegation (not chosen) | 74.9 / 69.9 | 67.8 / 64.9 |
| + article 14 hold-back (not chosen) | 75.6 / 71.1 | 67.8 / 64.2 |

paired bootstrap, frozen graph minus knn vote, all 1,000: b micro +2.2 [+0.8, +3.7] p=0.001,
b macro +3.9 p=0.020, a micro +1.4 p=0.080.

## consequences
- the gain comes mostly from aggregating more precedents (50, not 10) with a base-rate
  correction; the convention concepts add a little; co-allegation and the hold-back rule do not
  earn their keep and are switched off. this is reported as is.
- the llm prompt of the graph system was not tuned at all (one configuration). that is a
  handicap for the graph, not for the baseline, and the report says so.
- article 14 is alleged without any other of the 10 labels in 52 of 444 training cases (its
  partner is often an article outside the label set), which is why a hard accessory rule hurts.
