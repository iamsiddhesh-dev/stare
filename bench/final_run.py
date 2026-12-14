"""Run the frozen systems on the frozen test ids, interleaved in chunks (needs GEMINI_API_KEY).

    uv run python -m bench.final_run                      # rag and graph_rag, chunks of 25
    uv run python -m bench.final_run --systems llm_only

Chunk 1 of every system runs, then chunk 2 of every system, and so on, so a quota cut never
leaves one system far ahead of another. A logged chunk is skipped, so a restart resumes where it
stopped (answers already fetched come from the cache). Every attempt, including a stopped one,
is a line in bench/results/test_attempts.jsonl. Exit code 3 means the model stopped answering
(the free daily quota): start the same command again when quota is back.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime

from bench import run as bench_run
from core.llm import CACHE_DIR

SYSTEMS = ["rag", "graph_rag"]
CHUNK = 25
TAG = "final"
FREEZE = "32b39dd"  # the config and prompt code the test runs use (docs/adr/0012)
FROZEN_PATHS = ["core", "bench/config.yaml", "bench/metrics.py", "bench/test_ids.json"]
ATTEMPTS = bench_run.RESULTS / "test_attempts.jsonl"

SILENT_S = 300  # no new answer for this long: stop
SLOW_WINDOW_S = 600  # or fewer than SLOW_ANSWERS new answers in this long (a quota trickle)
SLOW_ANSWERS = 5


def check_frozen() -> None:
    """Refuse to touch the test set unless prediction code equals the freeze and is committed."""
    changed = subprocess.run(
        ["git", "diff", "--name-only", FREEZE, "--", *FROZEN_PATHS],
        capture_output=True,
        text=True,
        cwd=bench_run.ROOT,
        check=True,
    ).stdout.strip()
    if changed:
        raise SystemExit(f"frozen files differ from {FREEZE}:\n{changed}")
    sha = bench_run.git_sha()
    if sha.endswith("-dirty"):
        raise SystemExit("uncommitted changes; commit before a test run")


def stalled(now: float, started: float, answered_at: list[float]) -> bool:
    if now - max([started, *answered_at]) > SILENT_S:
        return True
    recent = sum(t > now - SLOW_WINDOW_S for t in answered_at)
    return now - started > SLOW_WINDOW_S and recent < SLOW_ANSWERS


def count_answers() -> int:
    return sum(1 for _ in CACHE_DIR.glob("*/*.json"))


def kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    proc.wait()


def run_chunk(system: str, offset: int, size: int) -> str:
    command = [sys.executable, "-u", "-m", "bench.run", "--system", system, "--split", "test"]
    command += ["--final", "--tag", TAG, "--offset", str(offset), "--limit", str(size)]
    started = time.monotonic()
    before = seen = count_answers()
    answered_at: list[float] = []
    proc = subprocess.Popen(command, cwd=bench_run.ROOT, stdout=subprocess.DEVNULL)
    status = None
    while status is None:
        time.sleep(5)
        now, total = time.monotonic(), count_answers()
        answered_at += [now] * (total - seen)
        seen = total
        code = proc.poll()
        if code is not None:
            status = "ok" if code == 0 else "error"
        elif stalled(now, started, answered_at):
            kill_tree(proc)
            status = "stalled"
    line = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "git": bench_run.git_sha(),
        "system": system,
        "offset": offset,
        "limit": size,
        "status": status,
        "new_answers": count_answers() - before,
        "seconds": round(time.monotonic() - started),
    }
    ATTEMPTS.parent.mkdir(parents=True, exist_ok=True)
    with ATTEMPTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    print(json.dumps(line), flush=True)
    return status


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--systems", nargs="+", default=SYSTEMS)
    args = parser.parse_args(argv)
    check_frozen()
    config = bench_run.load_config()
    total = json.loads((bench_run.BENCH / "test_ids.json").read_text(encoding="utf-8"))["count"]
    for offset in range(0, total, CHUNK):
        for system in args.systems:
            params = bench_run.system_params(config, system, None)
            run_id = bench_run.make_run_id("test", "dev", system, TAG, params, offset)
            if bench_run.already_logged(run_id):
                continue
            status = run_chunk(system, offset, min(CHUNK, total - offset))
            if status != "ok":
                raise SystemExit(3 if status == "stalled" else 1)
    print(f"done: {', '.join(args.systems)} on {total} test ids")


if __name__ == "__main__":
    main()
