"""The model behind the API: the benchmark's cached client, tuned for a web request.

Two caches. ``backend/demo_cache`` is committed: it holds the answers for the example matters on
the Analyze screen, so they work with no key, no quota and no wait. Everything else is cached
under the state directory. A request never waits out a long backoff: after one retry it fails with
``llm_unavailable`` and the UI offers the graph-only result.
"""

from pathlib import Path

from backend.app import ROOT
from backend.app.settings import Settings
from core.llm import LLM, CacheMiss, Reply, cache_key, cache_path

DEMO_CACHE = ROOT / "backend" / "demo_cache"


class Chat:
    def __init__(self, settings: Settings, write_dir: Path | None = None):
        common = {"model": settings.model, "provider": settings.provider}
        self.shipped = LLM(**common, offline=True, cache_dir=DEMO_CACHE)
        self.live = LLM(
            **common,
            offline=settings.offline,
            cache_dir=write_dir or settings.state_dir / "llm_cache",
            min_interval=0,
            max_retries=1,
            timeout=45,
        )

    def chat(self, messages: list[dict[str, str]]) -> Reply:
        try:
            return self.shipped.chat(messages)
        except CacheMiss:
            return self.live.chat(messages)

    def forget(self, messages: list[dict[str, str]]) -> None:
        """Drop an unreadable answer, so the next try asks again instead of replaying it."""
        key = cache_key(self.live.model, messages, self.live.params)
        cache_path(key, self.live.cache_dir).unlink(missing_ok=True)
