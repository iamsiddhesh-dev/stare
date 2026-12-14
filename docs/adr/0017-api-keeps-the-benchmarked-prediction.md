# 0017. The API keeps the benchmarked prediction and explains it in a second call

Date: 2026-12-14. Status: accepted.

## Context
The product must return, per provision, a cited answer and one summary of the matter. The
benchmarked system (`graph_rag`) returns only article labels and one-line rationales with no
citations.

## Decision
Retrieval, the context block and the first model call are the frozen `graph_rag`, unchanged. A
second call receives the chosen articles and numbered sources and writes the cited text. A
provision is `likely` only when the model and the graph agree; either one alone is
`needs_review`.

## Consequences
- The published numbers describe what the product runs: on eight development cases the API's
  prompt is byte-identical to the benchmark's (same cache key).
- Two calls per analysis instead of one, about twice the quota and latency.
- Rejected: one call that predicts and explains. It would change the benchmarked prompt, so the
  numbers would no longer be about the product.
