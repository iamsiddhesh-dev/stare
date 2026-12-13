# 0010: the graph prompt lists only the strong candidates

status: accepted, 2026-12-13 (supersedes the prompt part of the first freeze in 0009)

## context
the first frozen graph prompt listed up to 6 candidates: strong (score >= 1), moderate and
weak ones (weak only when the article is more common among the neighbours than overall). on the
50 tune cases with the benchmark model (`gemini-3.5-flash-lite`, 50 calls, logged as run
`dev-tune-graph-graph-frozen-7b992a`) it scored ecthr-b 77.8 / 67.7 against rag's 85.2 / 71.2
and llm-only's 84.4 / 74.4 on the same cases. the errors were one-sided: the model predicted 93
labels (rag 81, gold 72), with extra false positives on articles 5, 6 and 8. the model read the
candidate list as a menu.

the quota rule (at most about 200 benchmark calls in p2, 600 reserved for the test runs) left 150
calls: not enough for a second configuration on the tune cases and then the winner on the rest.

## decision
- compare prompt variants on a proxy model with its own free quota, `gemini-3.1-flash-lite`
  (answers in the gitignored debug cache, never reported as benchmark numbers), together with
  rag and llm-only on the same proxy for calibration. 50 tune cases each, micro / macro f1 %:

| proxy run | ecthr-b | ecthr-a |
|---|---|---|
| rag k=5 | 82.8 / 70.5 | 74.8 / 60.5 |
| graph, all candidates (first freeze) | 82.0 / 69.8 | 73.4 / 56.7 |
| graph, strong candidates only | 85.4 / 71.5 | 75.2 / 68.6 |
| llm-only | 83.8 / 77.1 | 76.6 / 63.2 |

- adopt `show: strong` (scoring unchanged) and freeze it as the final configuration
  (commit cf56eb3) before the benchmark model sees it.
- spend the last 150 benchmark calls on the 150 dev-sample cases outside the tune subset
  (`--ids rest`). no choice was made on those cases, so they are a held-out comparison with rag
  and llm-only on the same 150 cases (their answers are already cached from p1).

## consequences
- the proxy did not reproduce the size of the gap seen with the benchmark model (it is a
  weaker reader of the candidate list), so it ranks variants but does not predict scores.
- the graph's prompt had two configurations in total, rag's had six. stated in the report.
- the reported graph dev number is on 150 cases, not 200; the table says so.
