# 0018. Citations are checked by code, before display

Date: 2026-12-14. Status: accepted.

## Context
Courts now sanction invented citations. A prompt that says "cite only these" is not a guarantee.

## Decision
The model never writes a source: the server builds every label, quote and link from the graph and
the official texts, and the model may only write `[n]`. Every document is resolved in HydraDB
before it is shown. Every sentence the model wrote is checked: an unknown number loses its marker
(SelfGraph `check_citations`), and a sentence naming a case, application number, law report, or
an article or protocol the graph does not hold is removed. Removals are reported in the UI.

## Consequences
- A shown citation cannot be invented. This does not prove the sentence follows from the source,
  and the docs say so.
- The check errs towards removing: a correct mention of, say, Article 41 is dropped, because the
  graph holds no text for it.
- SelfGraph's "unsupported words" lint is not used: it flags ordinary paraphrase.
