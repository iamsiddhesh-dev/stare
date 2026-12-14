"""Export what the API reads from the dataset, so a server needs no dataset library.

    uv run python scripts/build_api_bundle.py     # -> data/api/cases.sqlite

Run it where `make data` has run (at image build time on the server). The indexes in
data/index, the embedding model in data/models and data/convention ship next to it.
"""

import argparse
from pathlib import Path

from core.data import casedb, ecthr


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=casedb.CASES_DB)
    out = parser.parse_args().out
    rows = ecthr._dataset("b", "train")
    n = casedb.write(out, (row["text"] for row in rows))
    print(f"{n} cases -> {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
