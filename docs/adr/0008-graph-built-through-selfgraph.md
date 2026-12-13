# 0008: the whole legal graph goes into hydradb through selfgraph

status: accepted, 2026-12-13

## context
the hackathon rule: hydradb is the graph database and selfgraph turns text into the graph. the
graph has two kinds of input. the convention text is prose, so it needs extraction. the 9,000
training cases come with structured labels (alleged and violated articles), so they need no
extraction at all. p0 left open whether the case graph should go through selfgraph or be
written with raw cypher, because selfgraph stores every relation as a `RELATES` edge with the
type in `etype`, while raw cypher could use native edge types.

## decision
- convention: `insert.text` per article (23 texts: articles 1-18, 34, 35, protocol 1 articles
  1-3), level "max", with an llm. every entity selfgraph extracts from an article's text
  becomes a `Concept -ENGAGES-> Article` edge. the llm is `gemini-3.1-flash-lite` (its own free
  quota, so the benchmark model's quota is untouched) through `core/graph/llm_adapter.py`,
  which wraps our disk-cached client: 46 calls, 25.6k prompt + 11.7k completion tokens, cached in
  `bench/cache_build/` (committed), so `make graph ARGS=--offline` rebuilds with no key.
- cases: `insert.facts` (no extraction). measured: 200 cases + 313 edges in 0.8 s, the full
  9,000 cases in about 2 minutes. so there was no speed reason for raw cypher, and one write path
  keeps one id scheme (selfgraph's blake2b surrogate ids) that the retriever can address.
- statistics from the training labels (base rates on article nodes, `CO_ALLEGED` and concept
  lifts on edges) are computed in python and written as properties through `insert.facts`.
- each node or edge has exactly one writer with its final properties. a second writer with
  different properties makes selfgraph store a new revision on every rebuild (seen in the first
  build: 402 `ENGAGES` edges for 190 relations). counts filter on `is_current = true`.

## consequences
- `make graph` twice gives identical counts, history included (9,227 entities, 24,444 edges).
- question-time cypher must filter `r.etype` and `r.is_current`, and address nodes by
  `selfgraph.stores.hydradb._sk(namespace, string_id)`.
- the accessory rule for article 14 is not in the llm extraction (it extracted
  `article 14 PROHIBITS discrimination` but not that it only applies with another right), so
  `ACCESSORY_TO` is derived by a text rule over the convention ("enjoyment of the rights and
  freedoms set forth"), with the article's source as evidence. stated, not hidden.
