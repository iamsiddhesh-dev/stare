"""Check a running Stare server: the container on a laptop or the deployed one.

    python scripts/smoke_deploy.py https://stare-law-api.onrender.com --origin https://stare-law.onrender.com

Standard library only. The sample analysis replays from the committed answers, so a default run
asks the model nothing; --live adds one analysis with new facts (two free-tier model calls).
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

SAMPLE_FACTS = (
    "The applicant, a journalist, was arrested on 3 March 2021 after publishing articles "
    "criticising the regional government. He was held in pre-trial detention for 14 months "
    "without a review of the lawfulness of his detention. His requests for release were "
    "rejected without reasons. During detention he was denied access to a lawyer for the first "
    "48 hours."
)
NEW_FACTS = (
    "The applicant's house was demolished by the municipality without a court order and "
    "without compensation. The domestic courts dismissed the claim after eleven years."
)
SAMPLE = {"facts": SAMPLE_FACTS, "date": "2021-03-03", "pack": "echr"}


def call(base: str, method: str, path: str, body=None, origin: str | None = None):
    headers = {"content-type": "application/json"} if body else {}
    if origin:
        headers["origin"] = origin
    request = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode() if body else None,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, response.headers, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, error.headers, json.loads(error.read() or b"null")


def wake(base: str, limit: int = 240) -> float:
    started = time.monotonic()
    while time.monotonic() - started < limit:
        try:
            status, _, body = call(base, "GET", "/health")
            if status == 200 and body["status"] == "ready":
                print(f"ready: {body}")
                return time.monotonic() - started
        except (OSError, ValueError):
            pass  # still starting: refused, reset or the host's loading page
        time.sleep(2)
    sys.exit(f"not ready after {limit} s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="the api's address")
    parser.add_argument("--origin", help="the web app's address, to check CORS")
    parser.add_argument("--live", action="store_true", help="also ask the model about new facts")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    print(f"woke in {wake(base):.0f} s")
    failed = []

    def check(name: str, method: str, path: str, body=None, expect=lambda b: True):
        started = time.monotonic()
        status, headers, out = call(base, method, path, body, args.origin)
        ok = status == 200 and bool(expect(out))
        if ok and args.origin:
            ok = headers.get("access-control-allow-origin") == args.origin
        took = time.monotonic() - started
        print(f"{'ok ' if ok else 'BAD'} {took:6.1f} s  {name}")
        if not ok:
            failed.append(name)
            print(f"      HTTP {status}: {json.dumps(out)[:400]}")
        return out

    check(
        "sample analysis, citations verified, precedents, summary",
        "POST",
        "/analyze",
        SAMPLE,
        lambda b: (
            b["citations_verified"]
            and b["summary"]
            and any(p["precedents"]["supports"] for p in b["provisions"])
        ),
    )
    check(
        "graph-only analysis (no model)",
        "POST",
        "/analyze",
        {**SAMPLE, "facts": NEW_FACTS, "mode": "graph_only"},
        lambda b: b["provisions"],
    )
    check("past case", "GET", "/cases/42", expect=lambda b: b["facts"])
    check("india pack", "GET", "/packs/in-bns", expect=lambda b: b["rows"] and not b["sample"])
    check("benchmark", "GET", "/benchmark")
    matters = check("matters", "GET", "/matters", expect=lambda b: b["matters"])
    if isinstance(matters, dict) and matters.get("matters"):
        first = matters["matters"][0]["id"]
        check("one matter", "GET", f"/matters/{first}", expect=lambda b: b["audit"] is not None)
        check("law watch", "GET", f"/matters/{first}/law-watch")
    if args.live:
        check(
            "new facts, model asked",
            "POST",
            "/analyze",
            {**SAMPLE, "facts": NEW_FACTS},
            lambda b: b["mode"] == "full" and b["provisions"],
        )
    sys.exit(f"failed: {', '.join(failed)}" if failed else 0)


if __name__ == "__main__":
    main()
