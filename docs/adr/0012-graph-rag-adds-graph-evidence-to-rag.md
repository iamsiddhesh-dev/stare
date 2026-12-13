# 0012: graph_rag adds a graph evidence block to rag's exact context

status: accepted, 2026-12-13 (owner decision "redesign the graph"; supersedes the graph freeze in 0010)

## context
the first graph system replaced rag's evidence with the graph's candidate list and lost to rag
on dev ecthr-b micro (-3.2 on the 150 held-out ids). the redesign asks the cleanest question:
does adding the graph to rag help? so the context is rag's context, unchanged, plus one block.

## decision
- `graph_rag` (`core/retrievers/graph.py`, `GraphPlusRAG`): rag's context block exactly (same 5
  tf-idf cases with labels and excerpts, same 4 convention paragraphs, same closing line) plus
  a "graph evidence" block from the hydradb traversal: for each article alleged by one of rag's
  5 cases, or with lift >= 2 and share >= 15% in the wider neighbourhood, how many of the 50
  most similar cases alleged it, its usual share among all 9,000 cases, the lift in numbers and
  in words ("more common than usual for cases like this", "about as common as in all past
  cases", "less common than usual"), concept routes, and the article 14 accessory rule when
  article 14 is listed. under 200 tokens.
- llm-free basis (rag's cached dev answers, 200 ids): rag's predicted articles with graph lift
  below 1.2 were right 58% of the time (29/50), against 87% (230/265) at 1.2 or more; the lift
  bands come from that split.
- two variants on the 50 tune ids with the benchmark model (100 calls): `flags` (the block)
  b 83.9 / 70.5, a 63.2 / 51.8; `check` (the block plus one sentence: an article that appears
  in the past cases but is not more common than usual is weak evidence) b 85.3 / 71.4,
  a 72.6 / 60.9; rag on the same ids b 85.2 / 71.2, a 75.9 / 60.4. `check` chosen on b micro
  and committed (52b1f76) before the 150 held-out ids ran.
- held-out 150 ids (150 calls): graph_rag b 84.3 / 78.4, a 75.3 / 68.1; rag b 86.4 / 80.7,
  a 75.6 / 69.1. paired: b micro -2.1 [-4.1, -0.2], b macro -2.3, a micro -0.3 (ns).
- frozen for the test runs: `graph_rag`, variant `check` (bench/config.yaml), as the time box
  required whatever the result. it is the best graph variant on the headline metric (the first
  graph system scored 83.1 on the same ids).

## consequences
- adding the graph did not help rag on dev. the error pattern repeats in a milder form: the
  model adds articles the block names (245 labels predicted vs rag's 234; 16 cases worse, 6
  better), mostly articles 5, 6, 8 and p1-1. naming an article in the prompt acts as a
  suggestion even when the numbers say "about as common as usual".
- 3.5 calls used in p2c: 250 of the 300 allowed. no further variant was tried (50 calls could
  not cover the held-out ids). graph prompt configurations in total: graph 4 + graph_rag 2 = 6
  on the benchmark or proxy model; rag had 7.
- where the graph clearly adds value is reported separately and honestly: llm-free aggregation
  beats neighbour voting (+2.2 b micro on 1,000 dev cases, p=0.001), the as-of check (adr 0011),
  and the checkable per-article evidence in the product.
