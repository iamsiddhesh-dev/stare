"""Run the sample matter once and keep the result, so the demo starts with a real analysis.

    uv run python scripts/seed_demo.py     # needs HydraDB + graph; 2 model calls if not cached

Writes backend/app/data/sample_run.json (the seeded matter's analysis) and the two answers into
backend/demo_cache/, so "Try a sample" replays with no key and no quota.
"""

import json

from backend.app import settings
from backend.app.engine import Engine
from backend.app.llm import DEMO_CACHE, Chat
from backend.app.seed import SAMPLE_DATE, SAMPLE_FACTS, SAMPLE_RUN


def main() -> None:
    config = settings.load()
    engine = Engine(config, chat=Chat(config, write_dir=DEMO_CACHE))
    engine.warm()
    response = engine.analyze(SAMPLE_FACTS, SAMPLE_DATE)
    response = {"run_id": "run_ilyin_01", "matter_id": None, **response}
    SAMPLE_RUN.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(response, ensure_ascii=False, indent=1) + "\n"
    SAMPLE_RUN.write_text(text, encoding="utf-8", newline="\n")
    for p in response["provisions"]:
        print(f"Art. {p['id']} {p['status']} ({p['confidence']}): {p['answer']}")
        print(f"   removed: {p['citations']['hidden']}")
    print("summary:", response["summary"])
    print("verified:", response["citations_verified"], response["citation_count"])


if __name__ == "__main__":
    main()
