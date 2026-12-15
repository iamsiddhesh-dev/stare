# Stare: stand by the source

From the facts of a matter, Stare finds the legal provisions that apply, reads the law as it stood on the date that matters, and shows the path and the sources behind every answer, so a lawyer can check it instead of trusting it.

**Live demo:** https://stare-law.onrender.com · **API health:** https://stare-law-api.onrender.com/health · **Benchmark page:** https://stare-law.onrender.com/benchmark

**Videos:** [technical walkthrough (4 min)](https://youtu.be/QQi6wRUt14Y) · [launch video (1 min)](https://youtu.be/LfVGdMiwkt8)

The demo runs on a free server. If it has been asleep, the first request takes about 35 seconds, sometimes longer. On the analyze screen, pick an example such as "Detention without review" and press Analyze. Please do not paste confidential facts: they go to Gemini's free tier.

![an analysis of the sample matter: article 5 likely applies, with its path and numbered sources](docs/img/analyze-result.jpg)

## the problem

Courts are now dealing with citations that do not exist. In July 2026 India's Supreme Court [set aside two tribunal orders](https://www.livelaw.in/supreme-court/citing-ai-generated-fake-precedents-is-advocate-misconduct-judgments-based-on-them-are-void-supreme-court-539634) that relied on judgments which did not exist or did not say what was claimed, and in [Mata v. Avianca](https://law.justia.com/cases/federal/district-courts/new-york/nysdce/1:2022cv01461/575368/54) (New York, 2023) lawyers were sanctioned over six invented cases. A fluent answer that cannot be traced is work, not help. Law also changes: the same facts can fall under different rules depending on one date.

## what stare does

- ranks the provisions that engage the facts, and marks each **likely** or **needs review**. When the model and the graph disagree, it says so and asks counsel to decide.
- shows the **path**: facts, then similar past cases and legal concepts, then the article, with how often similar cases alleged it against the usual rate.
- numbers every source. Code checks that each `[n]` resolves to a node in the graph before the answer is shown; a sentence that names something the graph does not hold is removed, and the page says so.
- lists **precedents for and against**: similar cases where the same claim succeeded, and where it failed.
- states the version of the law **in force on the key date**, and flags saved matters when a dated rule they rely on has changed.

"Verified" means the cited document exists. It does not mean the document proves the sentence: that is the part a person still reads.

## results

LexGLUE ECtHR, **300 test cases frozen before any system existed** ([`bench/test_ids.json`](bench/test_ids.json)), each system run once, same model (`gemini-3.5-flash-lite`), same budget for the facts. The task: from the facts, which Convention articles did the applicant allege (ECtHR-B, the pre-registered headline) and which did the Court find violated (ECtHR-A). Micro / macro F1 in %, 95% bootstrap intervals. Source: [`bench/results/test.md`](bench/results/test.md).

| system | ECtHR-B micro | ECtHR-B macro | ECtHR-A micro | ECtHR-A macro |
|---|---|---|---|---|
| model only | **82.1 [79.7, 84.5]** | 72.2 [65.3, 77.1] | 73.8 [69.9, 77.5] | 77.7 [64.7, 81.0] |
| vector RAG | **80.7 [77.9, 83.2]** | 73.8 [64.6, 77.7] | 71.8 [68.0, 75.7] | 73.4 [63.2, 79.0] |
| Stare graph (RAG + graph) | **81.0 [78.6, 83.6]** | 76.6 [65.9, 78.9] | 73.4 [69.4, 77.4] | 69.6 [64.5, 73.1] |

**On the official test split, the graph system matched a strong vector RAG baseline and the model alone, within noise. I publish it as it came out.** No difference between the three is statistically significant, and the model alone scored highest on the headline.

Paired differences on the same cases:

| difference | task | micro (95% CI, p) | macro (95% CI, p) |
|---|---|---|---|
| Stare graph − vector RAG | ECtHR-B | +0.3 [-1.5, +2.1], p=0.357 | +2.8 [-0.5, +6.5], p=0.076 |
| Stare graph − vector RAG | ECtHR-A | +1.7 [-1.3, +4.6], p=0.128 | -3.8 [-10.0, +6.1], p=0.644 |
| vector RAG − model only | ECtHR-B | -1.4 [-3.5, +0.4], p=0.930 | +1.6 [-3.2, +8.1], p=0.352 |
| vector RAG − model only | ECtHR-A | -2.0 [-5.1, +0.8], p=0.910 | -4.3 [-9.5, +3.0], p=0.800 |
| Stare graph − model only | ECtHR-B | -1.1 [-3.1, +1.0], p=0.849 | +4.4 [-1.4, +10.2], p=0.146 |
| Stare graph − model only | ECtHR-A | -0.4 [-3.5, +2.9], p=0.598 | -8.1 [-11.1, +3.6], p=0.731 |

p is one-sided: the share of 1,000 resamples in which the first system does not score above the second.

**Why level.** Most likely the model already knows the Convention well: with no retrieval at all it is in the same range, so five similar cases and a graph block add little on this task. On the 150 held-out development cases the graph system was behind vector RAG on the headline (84.3 against 86.4, difference -2.1 [-4.1, -0.2]): naming an article in the prompt nudged the model to add it, even when the graph's own numbers said it was no more common than usual ([`docs/adr/0012`](docs/adr/0012-graph-rag-adds-graph-evidence-to-rag.md)). RAG's development gain over the model alone did not carry to the test cases either.

So the case for Stare is not a higher score. It is that each answer arrives with something you can check: a path, sources that resolve, precedents on both sides, a dated rule and an honest "needs review".

**A supplementary check on dates.** This is my own set, built from the Protocol texts; see [`docs/adr/0011`](docs/adr/0011-evidence-table-and-as-of-check.md) for its limits. 33 questions about which rule applied on a given date, same model (`gemini-3.1-flash-lite`), prompt and documents for both: graph 33/33, vector RAG 21/33. The graph's dated rules were written from the same clauses as the questions, so this is not an independent benchmark. It shows that rules stored with valid-from dates answer a question that passage retrieval over today's text often gets wrong. Details: [`bench/results/asof.md`](bench/results/asof.md).

## cost and latency per question

The benchmarked model call, on the test cases. Cost is tokens at the published paid price; on the free tier the actual cost was $0.

| system | tokens per question | cost per question (paid price) | p50 / p95 latency s |
|---|---|---|---|
| model only | 2,711 | $0.00101 | 1.312 / 2.503 |
| vector RAG | 3,817 | $0.00133 | 1.086 / 2.451 |
| Stare graph (RAG + graph) | 4,044 | $0.00141 | 1.125 / 1.69 |

Latency is the model call only. Retrieval adds a median of about 1.1 s for the graph system and 0.8 s for RAG (measured on development cases, on a laptop). The product makes a second model call to write the explanation, which is not in the table. On the free server the cached sample answers in 2 to 4 s and new facts take about 17 s. Building the graph once costs about $0.024 at the paid price.

## how it works

```mermaid
flowchart LR
  F["facts + key date"] --> T["TF-IDF: similar cases<br/>out of 9,000 past judgments"]
  T --> G[("HydraDB graph<br/>written through SelfGraph")]
  F --> G
  G --> E["graph evidence block<br/>counts, usual rate, lift, concepts"]
  T --> R["5 similar cases<br/>+ 4 Convention paragraphs"]
  R --> M["Gemini: which articles"]
  E --> M
  M --> X["Gemini: explain, pointing at sources by number"]
  G --> S["numbered sources<br/>precedents for and against<br/>dated rules"]
  S --> X
  X --> C{"citation check in code:<br/>does every [n] resolve in the graph?"}
  C --> A["likely / needs review"]
```

1. **Neighbours.** TF-IDF finds the 50 most similar past cases (chosen over a small embedding model on development data, [`docs/adr/0004`](docs/adr/0004-tfidf-case-retrieval.md)).
2. **Traversal.** HydraDB returns which articles those cases alleged and violated, which Convention concepts in the facts engage which article, and the accessory rule for Article 14.
3. **Evidence block.** Plain arithmetic turns the paths into counts, the usual rate and the lift. No model is involved.
4. **Prediction.** The model sees vector RAG's exact context plus that short block, so the comparison isolates what the graph adds.
5. **Explanation and check.** A second call explains the result and may only point at sources by number. Code resolves every source in the graph and removes what does not resolve ([`docs/adr/0018`](docs/adr/0018-citations-are-checked-by-code.md)).

### what hydradb and selfgraph do here

The graph holds 9,338 entities and 24,536 edges including history: the Convention articles, 175 legal concepts extracted from their text, 9,000 training cases with `ALLEGES` and `VIOLATES` edges, and dated rules from Protocols 14 and 15. SelfGraph writes it (idempotently: a rebuild gives the same counts), extracts the concepts with evidence pointing at the source text, and reads rules `as_of` a date. HydraDB answers the traversals, for example:

```cypher
MATCH (c:Entity)-[r:RELATES]->(a:Entity)
WHERE c.id IN $ids AND r.etype = $t AND r.is_current = true
RETURN c.sid AS case_id, a.sid AS article
```

## law packs

| pack | content | status |
|---|---|---|
| European Convention on Human Rights (46 states) | Convention and Protocol texts, 9,000 ECtHR cases from 2001 to 2016, dated Protocol changes | full, benchmarked |
| India: IPC to BNS | 550 section mappings: 306 renumbered, 205 changed, 21 new, 18 deleted; which code applies by offence date (1 July 2024) | preview: statutes only, no case law, not benchmarked |

How the India pack was built and where its sources disagree: [`docs/packs/india.md`](docs/packs/india.md).

## reproduce

Needs [Docker](https://docs.docker.com/get-docker/), [uv](https://docs.astral.sh/uv/) and make (on Windows: `winget install ezwinports.make`). uv installs Python 3.12 itself. Built on an 8 GB laptop. No API key is needed.

```
git clone https://github.com/iamsiddhesh-dev/stare
cd stare
make setup                  # python environment
make data                   # lexglue ecthr (pinned revision) and the convention text
make index                  # retrieval indexes, a few minutes
make up                     # hydradb 0.5.0 in docker, on 127.0.0.1
make graph ARGS=--offline   # the graph, from the committed extraction cache, 5 to 15 minutes
make eval                   # rebuilds bench/results/dev.md and test.md from the committed answers
```

`git diff bench/results` should then show nothing. The test replay takes about 12 minutes. If `make graph` stops with a query timeout while printing counts at the very end, the graph is already written: carry on.

`make eval-fresh` calls the model again for the development runs instead of reading the cache (free `GEMINI_API_KEY` in `.env`). That is about 1,200 calls, more than two days of the free quota, and it overwrites cached answers, so use a throwaway clone. To spot-check one system: `uv run python -m bench.run --system rag --ids tune --refresh --no-log`. The test runs are not repeated: each frozen system ran once, and every attempt is logged in [`bench/results/test_attempts.jsonl`](bench/results/test_attempts.jsonl).

How the harness works and the rules it follows: [`bench/README.md`](bench/README.md).

## run the app locally

```
make api                          # http://127.0.0.1:8000, after the steps above
npm --prefix frontend ci
npm --prefix frontend run dev     # set VITE_API_URL=http://127.0.0.1:8000 in frontend/.env.local
```

The six examples replay with no key. Other facts need `GEMINI_API_KEY`, or choose the graph-only result. Without `VITE_API_URL` the web app runs on sample data. API: [`docs/api.md`](docs/api.md). `make check` runs lint and tests.

## deploy

One 512 MB container (HydraDB and the API, [`infra/Dockerfile`](infra/Dockerfile)) and a static site, both described in [`render.yaml`](render.yaml). The graph, indexes, embedding model and case facts are built beforehand and published as a release asset, so the server never builds anything. In Render choose new > blueprint, pick the repository and paste a free Gemini key as `GEMINI_API_KEY`; if a service gets a different address, update `STARE_CORS_ORIGINS` and `VITE_API_URL`. Check it with:

```
uv run python scripts/smoke_deploy.py https://stare-law-api.onrender.com --origin https://stare-law.onrender.com
```

A free instance sleeps after 15 idle minutes and saved matters then reset to the sample data; [`keep-warm.yml`](.github/workflows/keep-warm.yml) can ping it (set the repository variable `KEEP_WARM_URL`). To rebuild the release asset after the graph or an index changes, use [`scripts/pack_artifacts.py`](scripts/pack_artifacts.py). Why one container: [`docs/adr/0020`](docs/adr/0020-one-free-container-with-a-baked-graph.md).

## limitations

- **No accuracy gain.** On the test cases the graph did not improve on vector RAG or on the model alone.
- **Ten articles.** LexGLUE labels Articles 2, 3, 5, 6, 8, 9, 10, 11, 14 and Protocol 1 Article 1. Other articles are not ranked; at most two are suggested under "Also check by hand".
- **Labels are a record, not a ruling on your facts.** ECtHR-B is what each applicant alleged, ECtHR-A what the Court found.
- **Past cases are anonymised.** The dataset has no case names, so they appear as "LexGLUE #n" with an excerpt and no link to HUDOC, the Court's database. Cases run from 2001 to 2016.
- **A citation that resolves can still fail to support its sentence.** Read the source.
- **Dates.** Only the dated rules that were encoded are applied; the key date does not rewrite the whole Convention text to that day.
- **India is a preview.** Statutes only, classified from two official comparison tables, not from reading both Acts.
- **A demo, not a product.** No accounts; a free model tier and a free server. It is a research tool, not legal advice.

## repository layout

| path | what |
|---|---|
| `core/` | data loading, graph build, retrievers, prompts, the India pack |
| `bench/` | harness, frozen ids, cached model answers, logged runs, results |
| `backend/app/` | the API, the citation check, dated rules |
| `frontend/` | the web app (React) |
| `infra/`, `render.yaml` | containers and deploy |
| `scripts/`, `tests/` | tooling and tests |
| `docs/` | decisions (`adr/`), API, graph output, packs |

## data and licenses

- Code: [MIT](LICENSE).
- [LexGLUE ECtHR](https://huggingface.co/datasets/coastalcph/lex_glue): CC BY 4.0 (Chalkidis et al.).
- [European Convention on Human Rights](https://www.echr.coe.int/documents/d/echr/convention_ENG): official English text, from the Court's site.
- [HydraDB](https://github.com/hydra-db/hydradb): Elastic License 2.0. [SelfGraph](https://github.com/hydra-db/selfgraph): Apache-2.0.
- India pack sources: a BPR&D comparison table and the NCRB section table; neither document is redistributed here.
