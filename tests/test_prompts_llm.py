import json

import pytest

from bench import run as bench_run
from core import llm, prompts


def test_truncate_keeps_whole_paragraphs_then_cuts_at_budget():
    facts = ["a" * 10, "", "b" * 10, "c" * 10]
    assert prompts.truncate_facts(facts, 100) == ["a" * 10, "b" * 10, "c" * 10]
    out = prompts.truncate_facts(facts, 15)
    assert out[0] == "a" * 10 and out[1].startswith("bbbb") and out[1].endswith("[...]")
    assert len(out) == 2


def test_parse_answer_normalises_article_names():
    text = (
        'Sure: {"alleged": ["Article 6", "art. 3", "Article 1 of Protocol No. 1", "13", "6"],'
        ' "violated": ["6"], "rationale": {"6": "long proceedings"}}'
    )
    answer = prompts.parse_answer(text)
    assert answer["alleged"] == ["3", "6", "P1-1"]  # label order, no duplicates, 13 dropped
    assert answer["violated"] == ["6"] and answer["ok"]


def test_parse_answer_flags_broken_json():
    assert prompts.parse_answer("no json here") == {
        "alleged": [],
        "violated": [],
        "rationale": {},
        "ok": False,
    }


def test_parse_answer_recovers_labels_when_rationale_breaks_json():
    text = '{"alleged": ["6", "P1-1"], "violated": ["6"], "rationale": {"6": "x", "P1-1"}}'
    answer = prompts.parse_answer(text)
    assert answer["alleged"] == ["6", "P1-1"] and answer["violated"] == ["6"]
    assert answer["ok"] == "repaired"


def test_prompt_titles_match_the_convention():
    from core.data import convention

    try:
        articles = {a["id"]: a["title"] for a in convention.load_articles()}
    except FileNotFoundError:
        pytest.skip("convention data not built (make data)")
    for label, title in prompts.TITLES.items():
        assert title.split(" (")[0] == articles[label]


def test_cache_key_changes_with_prompt_and_params():
    m = [{"role": "user", "content": "x"}]
    base = llm.cache_key("model", m, {"temperature": 0})
    assert base == llm.cache_key("model", m, {"temperature": 0})
    assert base != llm.cache_key("model", [{"role": "user", "content": "y"}], {"temperature": 0})
    assert base != llm.cache_key("model", m, {"temperature": 0.5})
    assert base != llm.cache_key("other", m, {"temperature": 0})


def test_offline_mode_replays_cache_and_refuses_misses(tmp_path):
    client = llm.LLM(model="m", offline=True, cache_dir=tmp_path)
    messages = [{"role": "user", "content": "hello"}]
    with pytest.raises(llm.CacheMiss):
        client.chat(messages)
    path = llm.cache_path(llm.cache_key("m", messages, client.params), tmp_path)
    path.parent.mkdir(parents=True)
    entry = {"text": "{}", "prompt_tokens": 5, "completion_tokens": 2, "latency_s": 1.5}
    path.write_text(json.dumps(entry))
    reply = client.chat(messages)
    assert reply.cached and reply.latency_s is None and reply.first_latency_s == 1.5
    assert client.calls_made == 0


def test_test_split_needs_final():
    with pytest.raises(SystemExit, match="--final"):
        bench_run.main(["--system", "llm_only", "--split", "test"])


def test_cache_replay_of_a_logged_run_is_not_logged_twice(tmp_path, monkeypatch):
    import json

    from bench import run as R

    log = tmp_path / "runs.jsonl"
    log.write_text(json.dumps({"run_id": "dev-tune-x"}) + "\n", encoding="utf-8")
    monkeypatch.setattr(R, "RUNS_LOG", log)
    assert R.already_logged("dev-tune-x")
    assert not R.already_logged("dev-tune-y")
