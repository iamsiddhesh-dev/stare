"""The Stare API. See docs/api.md for the contract."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]

# Loaded before any core module is imported, because core.paths reads STARE_DATA_DIR at import.
load_dotenv(os.environ.get("STARE_ENV_FILE") or ROOT / ".env")
