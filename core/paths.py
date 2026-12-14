"""Where the gitignored artefacts live: ``data/`` in the repo, or ``STARE_DATA_DIR``.

The indexes, model weights and the dataset cache are large and never committed. A git worktree
or a server image can keep them elsewhere and point at them with one variable.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("STARE_DATA_DIR") or ROOT / "data")
