"""Pack what the server image needs and git does not hold, into one release asset.

    uv run python scripts/pack_artifacts.py --store <a copy of hydradb's LOCAL_PATH>

Run after `make graph`, `python -m core.packs.india.load`, `make index` and `make api-bundle`,
with hydradb stopped so its store is at rest. The layout is what infra/Dockerfile unpacks:
``data/`` (the server's STARE_DATA_DIR) and ``store/`` (hydradb's LOCAL_PATH).
"""

import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path

from core.paths import DATA_DIR, ROOT

INDEX_FILES = ("tfidf.joblib", "articles.json", "articles.npy", "train_cases.json")


def model_files(models: Path):
    """The embedding model's snapshot and metadata, without the duplicate ``blobs``."""
    for repo in sorted(models.glob("models--*")):
        for path in sorted(repo.rglob("*")):
            if path.is_file() and path.relative_to(repo).parts[0] != "blobs":
                yield path


def add(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = 0o644
    tar.addfile(info, io.BytesIO(data))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--store", type=Path, required=True, help="copy of hydradb's LOCAL_PATH")
    parser.add_argument("--out", type=Path, default=ROOT / "var" / "stare-artifacts.tar.gz")
    args = parser.parse_args()

    files = {f"data/index/{n}": DATA_DIR / "index" / n for n in INDEX_FILES}
    files["data/convention/articles.json"] = DATA_DIR / "convention" / "articles.json"
    files["data/api/cases.sqlite"] = DATA_DIR / "api" / "cases.sqlite"
    for path in model_files(DATA_DIR / "models"):
        files[f"data/models/{path.relative_to(DATA_DIR / 'models').as_posix()}"] = path
    store = sorted(p for p in args.store.rglob("*") if p.is_file())
    if not store:
        raise SystemExit(f"{args.store} holds no files")
    for path in store:
        files[f"store/{path.relative_to(args.store).as_posix()}"] = path

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(args.out, "w:gz") as tar:
        for name, path in files.items():
            data = path.read_bytes()
            if path.name == "files_metadata.json":  # written with the builder's path separator
                keys = json.loads(data)
                data = json.dumps({k.replace("\\", "/"): v for k, v in keys.items()}).encode()
            add(tar, name, data)

    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(f"{len(files)} files -> {args.out} ({args.out.stat().st_size / 1e6:.0f} MB)")
    print(f"sha256 {digest}")


if __name__ == "__main__":
    main()
