# 0004: tf-idf finds the similar cases; bge-small is kept for convention text

status: accepted, 2026-12-13

## context
the plan said: embed training facts by paragraph with bge-small and retrieve similar cases. on
this 4-core laptop bge-small embeds about 18 paragraphs a second, so all 212,878 training
paragraphs would take over three hours. we embedded a fixed sample instead (8 evenly spaced
paragraphs per case, cut at 128 tokens: 69,863 paragraphs, 85 minutes) and compared it with a
tf-idf index over the full facts (word 1-2 grams, sublinear tf, 100k features, under a minute).

## decision
we compared retrievers without spending llm calls: for all 1,000 dev cases, take the top-k
training cases and predict by similarity-weighted label voting, scored with the lexglue
scorer (`scripts/tune_retrieval.py`, `bench/results/retrieval_tuning.json`).

| retriever | best b micro / macro | a micro / macro | gold b labels in top 10 |
|---|---|---|---|
| tf-idf, full facts | 73.5 / 67.8 | 66.5 / 63.9 | 96.4% |
| bge-small, sampled paragraphs | 66.8 / 50.4 | 58.8 / 43.4 | 93.1% |
| hybrid (reciprocal rank fusion of both) | 72.0 / 58.5 | 64.1 / 49.9 | 95.4% |

tf-idf wins by 7 micro and 17 macro points, so rag (and p2's graph seeds) use tf-idf for case
retrieval. bge-small still ranks the convention paragraphs (62 chunks of the 10 label
articles), where the query is a paraphrase of the law rather than shared legal vocabulary.

## consequences
the fairness rule "same embedder" holds: every system that retrieves uses the same tf-idf
index and the same bge-small model. legal facts share precise terms ("pre-trial detention",
"expropriation") that lexical matching rewards; a small general embedder over 128-token
snippets loses them. a larger embedder might do better but costs time and ram we do not have.
