"""Everything that differs between a laptop and the server, read from the environment."""

import os
from dataclasses import dataclass
from pathlib import Path

from backend.app import ROOT

# The same exact pinned id the benchmark uses (bench/config.yaml); never a "latest" alias.
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL_NAMES = {
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite",
}


@dataclass(frozen=True)
class Settings:
    state_dir: Path  # SQLite database and the answers cached at run time
    cors_origins: tuple[str, ...]
    model: str
    provider: str
    offline: bool  # never call the model: only cached answers

    @property
    def model_name(self) -> str:
        return MODEL_NAMES.get(self.model, self.model)


def load() -> Settings:
    origins = os.environ.get(
        "STARE_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
    )
    return Settings(
        state_dir=Path(os.environ.get("STARE_STATE_DIR") or ROOT / "var"),
        cors_origins=tuple(o.strip().rstrip("/") for o in origins.split(",") if o.strip()),
        model=os.environ.get("STARE_LLM_MODEL", DEFAULT_MODEL),
        provider=os.environ.get("STARE_LLM_PROVIDER", "gemini"),
        offline=os.environ.get("STARE_LLM_OFFLINE", "").lower() in ("1", "true", "yes"),
    )
