import json

from bench import final_run, test_report
from bench import run as bench_run


def test_chunks_cover_the_frozen_ids_in_order():
    ids = list(range(100, 160))
    parts = [bench_run.chunk(ids, offset, 25) for offset in range(0, 60, 25)]
    assert sum(parts, []) == ids and [len(p) for p in parts] == [25, 25, 10]
    assert bench_run.chunk(ids, 0, None) == ids


def test_run_ids_differ_per_chunk_and_dev_ids_are_unchanged():
    config = bench_run.load_config()
    params = bench_run.system_params(config, "graph_rag", None)
    first = bench_run.make_run_id("test", "dev", "graph_rag", "final", params, 0)
    assert first != bench_run.make_run_id("test", "dev", "graph_rag", "final", params, 25)
    logged = bench_run.RUNS_LOG.read_text(encoding="utf-8").splitlines()
    old = [r for r in map(json.loads, logged) if r["split"] == "dev" and r["system"] == "graph_rag"]
    last = old[-1]
    assert (
        bench_run.make_run_id("dev", last["ids"], "graph_rag", last["tag"], last["params"])
        == last["run_id"]
    )


def test_completed_prefix_stops_at_the_first_gap():
    base = {"split": "test", "final": True, "system": "rag", "tag": "final", "n": 25}
    records = [{**base, "offset": o} for o in (0, 25, 75)]
    assert test_report.completed_prefix(records, "rag") == 50
    assert test_report.completed_prefix(records, "graph_rag") == 0


def test_stall_detection():
    assert not final_run.stalled(200, 0, [])  # loading
    assert final_run.stalled(400, 0, [50])  # silent for over five minutes
    assert not final_run.stalled(700, 0, [690 - i * 10 for i in range(60)])
    assert final_run.stalled(700, 0, [300, 450, 650])  # a trickle
