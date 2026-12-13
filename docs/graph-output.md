# Graph retriever output (for the API and the UI)

`core.retrievers.graph.GraphRAG().run(facts)` returns `(paths, candidates)`. `GraphRAG.context`
and `GraphVote.predict` put the candidates in `info["candidates"]` (and each benchmark run stores
them per case in `bench/results/preds/<run_id>.jsonl`). One candidate, `Candidate.as_dict()`:

```json
{
  "article": "5",
  "title": "Right to liberty and security",
  "score": 1.62,
  "support": "strong",
  "share_alleged": 0.58,
  "share_violated": 0.41,
  "prior": 0.21,
  "lift": 2.76,
  "cases_alleging": 27,
  "seeds": 50,
  "path": "27 of 50 most similar past cases alleged it (weighted 58% vs 21% of all cases, lift 2.8x); facts mention \"pre-trial detention\" (Convention text, lift 3.1x)",
  "evidence": ["case:4211", "case:917", "case:30", "echr:5"],
  "routes": {
    "precedent": [{"case": "case:4211", "similarity": 0.4123}],
    "concepts": [{"concept": "pre-trial detention", "id": "concept:pre-trial-detention",
                  "article": "5", "lift": 3.1, "cases": 812, "source": "echr:5"}],
    "rules": []
  }
}
```

Fields:
- `article`: label id ("2".."14", "P1-1"); `title`: official short title.
- `score`: graph score; `>= 1.0` means the graph alone predicts the article (the LLM-free
  `graph_vote` system). `support`: `strong` (>= 1), `moderate` (>= 0.5), `weak` (> 0).
- `share_alleged` / `share_violated`: similarity-weighted share of the seed cases that alleged /
  were found to violate the article. `prior`: share of all 9,000 training cases alleging it.
  `lift` = `share_alleged / prior` (the base-rate correction in one number).
- `path`: one human-readable sentence, shown as is in the UI and in the LLM prompt.
- `evidence`: ids to open as sources. `case:<n>` = LexGLUE ECtHR training case n (graph node
  `Case`, facts via `core.retrievers.rag.train_facts(n)`); `echr:<article>` = the Convention
  article's text as SelfGraph ingested it (SelfGraph `Source` id; text via
  `core.data.convention.load_articles()`).
- `routes`: the structured paths behind `path`: `precedent` (top 3 backing seed cases with
  their similarity), `concepts` (Concept -ENGAGES-> Article routes whose concept occurs in the
  facts, with the training lift), `rules` (ACCESSORY_TO notes for Article 14).

Candidates come sorted by `score`, strongest first. Articles with no support at all are left out.
The model's final answer (`alleged`, `violated`, `rationale`) comes from the shared prompt
(`core/prompts.py`); the UI shows each predicted article next to its candidate's path.

## Evidence table (all 10 articles, no verdict)

`info["evidence_table"]` (every graph run, and `evidence_table(paths, params)` directly) holds one
row per label article, including articles no similar case alleged. It is what the UI shows under
the answer ("Evidence across all 10 articles"); it is not in the frozen prompt.

```json
{"article": "5", "title": "Right to liberty and security", "similar_alleging": 27, "seeds": 50,
 "share_alleged": 0.58, "prior": 0.21, "lift": 2.76, "violated_among_them": 19,
 "concepts": [{"concept": "pre-trial detention", "lift": 3.1}],
 "evidence": ["case:4211", "case:917", "case:30", "echr:5"]}
```

`similar_alleging` of `seeds` = how many of the most similar past cases alleged it;
`share_alleged` is the similarity-weighted version; `prior` = share of all training cases;
`lift` = `share_alleged / prior`; `violated_among_them` = of those cases, how many the Court
found violated it.

`graph_rag` (the frozen system) also returns `graph_block_articles`, the articles its prompt
block named, and the same `evidence_table`. For the UI, the lift has plain words
(`core.retrievers.graph.lift_words`): "more common than usual for cases like this" (lift >= 1.2),
"about as common as in all past cases" (0.8-1.2), "less common than usual" (< 0.8).
