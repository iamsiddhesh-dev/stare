# 0014: the frontend defines the api contract and runs on a mock of it

status: accepted, 2026-12-13

## context
the backend comes after the frontend. if the screens are built on loose sample objects, joining
the two becomes a rewrite.

## decision
- `frontend/src/api/types.ts` is the contract and `docs/api.md` explains it. field names for graph
  evidence are the ones the retriever already returns (`docs/graph-output.md`).
- screens only talk to an `Api` interface. `mock.ts` and the fetch client both implement it;
  setting `VITE_API_URL` at build time picks the real one and drops the mock from the bundle.
- the mock behaves like the service will: a cold start, a slow analysis, typed errors, saved
  matters and an audit trail in memory.
- anything that changes with new runs (scores, example cases, verdicts, snapshot size) is part of
  the `/benchmark` response, so p4 results do not need a frontend change to the numbers.
- a response says when it is canned (`sample: true`), and the screen says so to the user.

## consequences
p5 implements ten endpoints and changes one environment variable. some sentences on the landing
and benchmark pages still state numbers in prose (faq answers, section leads); they must be
checked by hand when test results land.
