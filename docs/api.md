# API contract

What the web app expects from the backend. The exact types are in
[`frontend/src/api/types.ts`](../frontend/src/api/types.ts), and
[`frontend/src/api/mock.ts`](../frontend/src/api/mock.ts) is a working example of every response.
If this page and `types.ts` disagree, `types.ts` wins.

Build the app with `VITE_API_URL=https://host` to use a real backend. Without it the app runs on
the mock.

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

### `GET /health`

`status` is `ready` or `waking`. On a free host the server sleeps, so the app calls this before
every analysis and shows the "waking up" screen until it answers `ready` (it polls every second and
gives up after three minutes). It should answer at once, even while the graph is still loading.

### `POST /analyze`

```json
{ "facts": "The applicant ... (up to 16,000 characters)", "date": "2021-03-03",
  "pack": "echr", "mode": "full" }
```

`pack` is `echr` or `in-bns`. `mode` is `full` (default) or `graph_only`, which skips the language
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
                    "note": "From the final domestic decision.", "summary": "The original rule."},
                   {"value": "4", "valid_from": "2022-02-01", "valid_to": null,
                    "note": "Protocol No. 15, ...", "summary": "For final decisions from 1 Feb 2022, ..."}
                 ]}]
    }
  }],
  "out_of_scope": [{"id": "18", "title": "Limitation on use of restrictions", "note": "..."}],
  "evidence_table": [{ "...": "info[\"evidence_table\"], all 10 articles" }]
}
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

The frozen `graph_rag` system returns `evidence_table` but no candidates. Build them for the response
with `score(paths, params)` from `core/retrievers/graph.py`: it is plain arithmetic over the same
traversal, needs no model call, and supplies `support`, `path` and `routes`.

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
`affects` marks a change that alters the answer for this matter.

`MatterDetail.audit` is newest first; `notes` are oldest first.

### `GET /benchmark`

The numbers on the landing page and the benchmark page. `split` says whether they are development
or test results, and `test_status` stays `pending` until the frozen test cases have run.
`ablation.held_out_delta_micro` is the graph's lead over nearest-case voting on the development
cases that were **not** used to choose its settings; the page shows it next to the all-cases figure.

The mock holds the development results as of 13 December 2026, where the `graph` system id means
the frozen `graph_rag`. When new runs land
(`bench/results/dev.md`, then the test tables), the backend serves them from here and the pages
follow without code changes, except the three example cases and their written verdicts, which are
part of this response too.

## Not covered

Sign-in. The app shows a fixed demo user ("A. Novak") and sends that name as `by`.
