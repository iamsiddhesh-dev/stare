# As-of check: graph vs vector RAG (our own supplementary check, not an official benchmark)

33 questions generated mechanically from the official Protocol 14 and 15 texts and frozen before any run (`bench/asof/questions.json`). Same model (`gemini-3.1-flash-lite`), same prompt, same documents; only the context block differs.

| system | accuracy | tokens / question |
|---|---|---|
| rag | 63.6% | 1079.5 |
| graph | 100.0% | 661.5 |

| rule | rag | graph |
|---|---|---|
| filing-limit | 3/9 | 9/9 |
| significant-disadvantage | 5/6 | 6/6 |
| domestic-tribunal-safeguard | 4/6 | 6/6 |
| relinquishment-objection | 5/6 | 6/6 |
| judge-age-rule | 4/6 | 6/6 |

Only graph right: 12; only rag right: 0; exact sign test p = 0.0005.
