# API contract

What the web app expects from the backend, and what `backend/app/` serves. The exact types are in
[`frontend/src/api/types.ts`](../frontend/src/api/types.ts), and
[`frontend/src/api/mock.ts`](../frontend/src/api/mock.ts) is a working example of every response.
If this page and `types.ts` disagree, `types.ts` wins. `tests/test_api.py` fails when the backend
and `types.ts` drift apart.

Build the app with `VITE_API_URL=https://host` to use a real backend. Without it the app runs on
the mock. Run the backend with `make api` (needs HydraDB, the graph and the indexes).

## Conventions

- JSON in and out, `snake_case` names.
- Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 with an offset (`2026-12-13T14:02:00+05:30`).
- The backend must allow the web app's origin with CORS (`GET`, `POST`, `PATCH`, `content-type`).
- Article ids are the label ids: `"2"` to `"14"` and `"P1-1"`.
- Errors use an HTTP error status and this body:

```json
{ "error": { "code": "llm_unavailable", "message": "The language model did not answer.",
             "ref": "req_7f2c91", "at": "2026-12-13T14:02:00+05:30" } }
```

`code` is one of `llm_unavailable` (the UI offers a graph-only result), `engine_unavailable`,
`pack_unavailable`, `not_found`, `bad_request`, `unknown`.

## Endpoints

| method and path | body | returns |
|---|---|---|
| `GET /health` | | `HealthResponse` |
| `POST /analyze` | `AnalyzeRequest` | `AnalyzeResponse` |
| `GET /analyses/{run_id}` | | `AnalyzeResponse` (a saved run) |
| `POST /audit/{run_id}/verify` | `VerifyRequest` | `AuditEvent` |
| `GET /matters` | | `MattersResponse` |
| `POST /matters` | `NewMatter` | `MatterDetail` |
| `GET /matters/{id}` | | `MatterDetail` |
| `PATCH /matters/{id}` | `MatterPatch` | `MatterDetail` |
| `POST /matters/{id}/notes` | `{by, text}` | `MatterNote` |
| `GET /matters/{id}/law-watch` | | `LawWatchResponse` |
| `GET /benchmark` | | `BenchmarkResponse` |
| `GET /cases/{number}` | | `CaseDetail` |
| `GET /packs/in-bns` | | `IndiaPack` |

### `GET /health`

`status` is `ready` or `waking`. On a free host the server sleeps, so the app calls this before
every analysis and shows the "waking up" screen until it answers `ready` (it polls every second and
gives up after three minutes). It answers at once; indexes, the embedding model and the graph load
in the background, and a failed load is retried on the next call. `nodes` and `edges` are the
counts of the last graph build (a live count scans every edge and times out).

### `POST /analyze`

```json
{ "facts": "The applicant ... (up to 16,000 characters)", "date": "2021-03-03",
  "pack": "echr", "mode": "full" }
```

`date` is the matter's key date: the date that decides which version of the law applies, such as
the offence date (India) or the date of the final domestic decision (ECHR filing limit). It is not
a hearing date. `pack` is `echr` or `in-bns`. `mode` is `full` (default) or `graph_only`, which skips the language
model: `answer` is `null`, `model` is `null` and every provision is `needs_review`.

The response, shortened:

```json
{
  "run_id": "run_7f2c91", "matter_id": null,
  "created_at": "2026-12-13T14:02:00+05:30",
  "facts": "...", "date": "2021-03-03", "pack": "echr", "mode": "full",
  "model": "Gemini 3.5 Flash-Lite", "graph_snapshot": "2026-12-13", "latency_ms": 2350,
  "sample": false,
  "provisions": [{
    "id": "5", "title": "Right to liberty and security",
    "status": "likely", "confidence": "strong",
    "answer": "... release pending trial [1], and a speedy court review [1][2].",
    "review_reason": null, "review_question": null,
    "graph": { "article": "5", "...": "one Candidate.as_dict(), see docs/graph-output.md" },
    "paths": [{
      "nodes": [
        {"id": "facts", "kind": "facts", "label": "Facts", "caption": null, "cites": [], "weak": false},
        {"id": "concept:5", "kind": "concept", "label": "“pre-trial detention”",
         "caption": "Concept · lift 3.1×", "cites": [1], "weak": false},
        {"id": "article:5", "kind": "article", "label": "Art. 5", "caption": "strong support",
         "cites": [], "weak": false}
      ],
      "edges": [
        {"from": "facts", "to": "concept:5", "label": null, "weak": false},
        {"from": "concept:5", "to": "article:5", "label": "engages", "weak": false}
      ]
    }],
    "sources": [{"n": 1, "kind": "convention", "id": "echr:5",
                 "label": "Convention text · Article 5 §§ 3–4", "text": "“...”", "url": "https://..."}],
    "in_force": {
      "version": "Convention as amended by Protocol No. 14",
      "valid_from": "2010-06-01", "valid_to": "2021-07-31",
      "notes": "...", "compare_date": "2022-03-01",
      "rules": [{"id": "filing-limit", "label": "Filing limit", "provision": "Article 35 § 1",
                 "unit": "months",
                 "versions": [
                   {"value": "6", "valid_from": null, "valid_to": "2022-01-31",
                    "note": "For a final domestic decision taken before 1 February 2022.", "summary": "..."},
                   {"value": "4", "valid_from": "2022-02-01", "valid_to": null,
                    "note": "For a final domestic decision taken on or after 1 February 2022 ...",
                     "summary": "..."}
                 ]}]
    }
  }],
  "out_of_scope": [{"id": "18", "title": "Limitation on use of restrictions", "note": "..."}],
  "evidence_table": [{ "...": "info[\"evidence_table\"], all 10 articles" }],
  "summary": {"text": "... [1][2]. The time limit to apply to the Court runs from ... [4].", "hidden": []},
  "citations_verified": true,
  "citation_count": 14
}
```

Each provision also carries `precedents` and `citations`:

```json
"precedents": {
  "supports": [{"id": "case:8698", "number": 8698, "similarity": 0.078, "excerpt": "...",
                "violation": true, "url": "/cases/8698"}],
  "against": [ "... the same shape, violation false ..." ],
  "supports_total": 36, "against_total": 4, "seeds": 50,
  "query": "MATCH (c:Entity)-[r:RELATES]->(a:Entity) WHERE c.id IN $ids AND r.etype = $t ..."
},
"citations": {"verified": 4, "hidden": [{"ref": "LexGLUE #91277", "reason": "..."}]}
```

Rules the UI relies on:

- **Order.** `provisions` are ranked, strongest first. The first one is selected.
- **Citations.** `[n]` in `answer` points to `sources[].n`, unique within one response. The same
  numbers go in `paths[].nodes[].cites`.
- **Paths.** Each path runs `facts → concept or precedent → article`. The UI draws one middle node
  per path, so send one or two paths per provision (top concept, then precedent).
- **Matter.** `matter_id` is the matter the run is saved in, or `null` (the UI then offers to save).
- **Status.** `needs_review` when the model and the graph disagree; fill `review_reason` and, if
  there is one, `review_question`.
- **Confidence** is the graph's support word. Never send a percentage as confidence.
- **In force.** The UI reads each rule on `date` and on `compare_date`, choosing the version whose
  `valid_from`/`valid_to` range holds that day (`null` means open ended).
- **`sample`** is `true` only for canned data. The UI then says so.

### How an answer is produced

1. Retrieval and the context block are exactly the frozen `graph_rag` system (`bench/config.yaml`),
   and the first model call is the benchmarked prompt: it names the articles. A development case
   gives a byte-identical prompt.
2. A provision is `likely` when the model and the graph agree (graph score 1 or more, or lift 1.2
   or more), and `needs_review` when only one of them names it.
3. A second call writes the cited answers, the summary and, at most, two out-of-scope articles
   from the numbered sources. It never writes a source.
4. The closing sentence of the summary (the filing limit) is written from the graph's dated rule,
   not by the model. The limit goes by the date of the final domestic decision (six months before
   1 February 2022, four months on or after it), so the sentence gives both and names no matter
   date.

`graph_only` mode skips both calls: the graph's strong candidates, each `needs_review`, with
`answer`, `summary` and `model` null.

### The citation guarantee

- Every source and precedent is looked up in HydraDB before it is shown: a past case as its
  `Entity` node, a Convention or Protocol article as its SelfGraph `Source` node with an
  `Evidence` record (`node` and `evidence` on each source). One that does not resolve is dropped.
- Every sentence the model wrote is checked (`backend/app/citations.py`). An `[n]` without a
  source loses the marker. A sentence naming a case, an application number, a law report, or an
  article or protocol the graph holds no text for is removed whole, unless the user's facts use
  those words. What was removed is in `hidden`.
- `citations_verified` is computed on the finished response: every `[n]` has a source and every
  document shown resolves.

Verified means the document exists and is the one shown. It does not mean the sentence follows
from it; that check stays with the reader.

### Graph evidence shown under "Why"

The fields of `graph` are exactly `Candidate.as_dict()` from
[`docs/graph-output.md`](graph-output.md): `cases_alleging` of `seeds`, `prior` (the usual rate),
`lift`, `routes.concepts`, `routes.rules` (the Article 14 accessory rule) and `path` (shown as is).
The UI turns `lift` into words with the same bands as `lift_words` in
`core/retrievers/graph.py`:

| lift | words |
|---|---|
| 1.2 or more | more common than usual for cases like this |
| 0.8 to 1.2 | about as common as in all past cases |
| below 0.8 | less common than usual for cases like this |

`graph` is `null` when the model named an article the graph did not rank.

The frozen `graph_rag` system returns `evidence_table` but no candidates. The backend builds them
with `score(paths, params)` from `core/retrievers/graph.py`: plain arithmetic over the same
traversal, with no model call.

### `POST /audit/{run_id}/verify`

```json
{ "provision_id": "6", "decision": "kept", "reason": "Charged on 5 Mar 2021", "by": "A. Novak" }
```

`decision` is `verified` (a likely provision), `kept` or `removed` (counsel's decision on one that
needs review). The returned `AuditEvent` is added to the matter that holds the run.

### Matters

`MattersResponse.stats` are counted by the server (hearings in the next 60 days depend on today's
date). `law_changes` is the number of entries in the pack's change log dated after the matter was
opened; `GET /matters/{id}/law-watch` returns those as `since_opened` and the rest as `earlier`.
The dates come from the graph's dated rule values. `affects` marks the filing limit when it
changed while the matter was open; the text says what the matter's key date (`relevant_date`)
implies.

`MatterDetail.audit` is newest first; `notes` are oldest first.

### `GET /benchmark`

The numbers on the landing page and the benchmark page. `split` says whether they are development
or test results, and `test_status` stays `pending` until the frozen test cases have run.
`ablation.held_out_delta_micro` is the graph's lead over nearest-case voting on the development
cases that were **not** used to choose its settings; the page shows it next to the all-cases figure.

`backend/app/data/benchmark.json` is what this endpoint serves. The web app imports the same file
at build time, so its public pages never wait for a sleeping server. It holds the
development results as of 13 December 2026, where the `graph` system id means the frozen
`graph_rag`. When the test results land, edit that file: the pages follow without code changes,
except the three example cases and their written verdicts, which are part of the file too.

### `GET /cases/{number}`, `GET /packs/in-bns`

A past case's full facts and labels, for the drawer a case citation opens. The India preview pack
reads `core.packs.india` when it is present; otherwise it serves illustrative rows with
`sample: true`.

## Not covered

Sign-in and rate limiting. The app shows a fixed demo user ("A. Novak") and sends that name as
`by`. Matters live in SQLite under `var/` and are seeded again when that file is gone.
