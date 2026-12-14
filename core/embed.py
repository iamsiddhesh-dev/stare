"""Local embeddings (bge-small via fastembed) and the indexes the retrievers read.

Built once by `make index` into data/index/ (gitignored, rebuilt from the dataset); the
training-paragraph vectors only by `make index-bge`:
- train_chunks.npy: float16, one row per sampled training paragraph, L2-normalised.
- train_chunks.json: for each row, the case id and paragraph number.
- train_cases.json: for each training case, its labels for task A and task B.
- articles.npy / articles.json: the label articles split into numbered paragraphs.

Why sampled paragraphs: bge-small on this 4-core laptop embeds about 18 paragraphs a second, so
all 212,878 training paragraphs would take over three hours. We embed up to
`PARAGRAPHS_PER_CASE` evenly spaced paragraphs per case, each cut at `MAX_TOKENS` tokens
(docs/adr/0004). The query side uses the same sampling, so both sides match.
"""

import ctypes
import json
import os
import re
from collections.abc import Sequence
from functools import cache

import numpy as np

from core.paths import DATA_DIR

INDEX_DIR = DATA_DIR / "index"
MODEL_DIR = DATA_DIR / "models"
MODEL = "BAAI/bge-small-en-v1.5"
MAX_TOKENS = 128
PARAGRAPHS_PER_CASE = 8


@cache
def embedder():
    from fastembed import TextEmbedding

    options = {}
    if os.environ.get("STARE_LOW_MEMORY"):  # a small server: same model, no spare buffers
        options = {"threads": 1, "enable_cpu_mem_arena": False}
    model = TextEmbedding(MODEL, cache_dir=str(MODEL_DIR), **options)
    model.model.tokenizer.enable_truncation(max_length=MAX_TOKENS)
    if options:
        release_memory()
    return model


def release_memory() -> None:
    """Hand the buffers freed while loading a model back to the system (glibc only)."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def clean_paragraph(text: str) -> str:
    """Drop the court's paragraph number ("12.  The applicant ...")."""
    return re.sub(r"^\s*\d+\.\s+", "", text).strip()


def sample_paragraphs(facts: Sequence[str], n: int = PARAGRAPHS_PER_CASE) -> list[int]:
    """Indices of up to n evenly spaced non-empty paragraphs, first and last included."""
    usable = [i for i, p in enumerate(facts) if clean_paragraph(p)]
    if len(usable) <= n:
        return usable
    picks = np.linspace(0, len(usable) - 1, n).round().astype(int)
    return [usable[i] for i in sorted(set(picks.tolist()))]


def embed(texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
    """L2-normalised float32 embeddings, in input order (batched by length for speed)."""
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    vectors = list(embedder().embed([texts[i] for i in order], batch_size=batch_size))
    out = np.zeros((len(texts), len(vectors[0])), dtype=np.float32)
    for row, i in enumerate(order):
        out[i] = vectors[row]
    out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
    return out


def article_chunks() -> list[dict[str, str]]:
    """The 10 label articles, one chunk per numbered paragraph (or the whole article)."""
    from bench.metrics import LABELS
    from core.data.convention import load_articles

    chunks = []
    for article in load_articles():
        if article["id"] not in LABELS:
            continue
        parts = [p.strip() for p in re.split(r"\n(?=\d+\.\s)", article["text"]) if p.strip()]
        for n, part in enumerate(parts, start=1):
            chunks.append(
                {
                    "id": f"{article['id']}#{n}",
                    "article": article["id"],
                    "title": article["title"],
                    "text": part,
                }
            )
    return chunks


def build_index(train_embeddings: bool = False) -> None:
    """Articles, training labels and the TF-IDF index (minutes). The bge vectors of training
    paragraphs (about 85 minutes) are only needed to rerun the retriever comparison."""
    import time

    from core.data import ecthr

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    chunks = article_chunks()
    np.save(INDEX_DIR / "articles.npy", embed([c["text"] for c in chunks]))
    (INDEX_DIR / "articles.json").write_text(json.dumps(chunks, indent=1), encoding="utf-8")
    print(f"articles: {len(chunks)} chunks")

    train_b = ecthr.load_split("b", "train")
    train_a = ecthr.load_split("a", "train")
    cases = [
        {"id": b["id"], "labels_a": a["labels"], "labels_b": b["labels"]}
        for a, b in zip(train_a, train_b, strict=True)
    ]
    (INDEX_DIR / "train_cases.json").write_text(json.dumps(cases), encoding="utf-8")

    from core.retrievers.rag import tfidf_index

    tfidf_index()
    print("tf-idf index: done", flush=True)
    if not train_embeddings:
        return

    meta, texts = [], []
    for case in train_b:
        for p in sample_paragraphs(case["facts"]):
            meta.append([case["id"], p])
            texts.append(clean_paragraph(case["facts"][p]))
    del train_a, train_b
    print(f"train: {len(texts)} paragraphs from {len(cases)} cases", flush=True)
    started = time.time()
    matrix = np.zeros((len(texts), 384), dtype=np.float16)
    step = 4000  # embed in slices so progress shows and memory stays flat
    for start in range(0, len(texts), step):
        matrix[start : start + step] = embed(texts[start : start + step]).astype(np.float16)
        done = min(start + step, len(texts))
        print(f"  {done}/{len(texts)}  {time.time() - started:.0f}s", flush=True)
    np.save(INDEX_DIR / "train_chunks.npy", matrix)
    (INDEX_DIR / "train_chunks.json").write_text(json.dumps(meta), encoding="utf-8")


@cache
def train_labels() -> list[dict]:
    """Labels for task A and B of every training case (written first by `make index`)."""
    path = INDEX_DIR / "train_cases.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run `make index`")
    return json.loads(path.read_text())


@cache
def load_index() -> dict:
    """Everything the retrievers need, loaded once per process."""
    if not (INDEX_DIR / "train_chunks.npy").exists():
        raise FileNotFoundError(f"{INDEX_DIR} is missing; run `make index`")
    chunk_meta = np.array(json.loads((INDEX_DIR / "train_chunks.json").read_text()), dtype=int)
    chunks = np.load(INDEX_DIR / "train_chunks.npy").astype(np.float32)
    cases = train_labels()
    # Case vector = normalised mean of its sampled paragraph vectors.
    case_ids = chunk_meta[:, 0]
    case_vecs = np.zeros((len(cases), chunks.shape[1]), dtype=np.float32)
    np.add.at(case_vecs, case_ids, chunks)
    case_vecs /= np.linalg.norm(case_vecs, axis=1, keepdims=True) + 1e-12
    return {
        "chunks": chunks,
        "chunk_case": case_ids,
        "chunk_para": chunk_meta[:, 1],
        "case_vecs": case_vecs,
        "cases": cases,
    }


@cache
def article_index() -> tuple[list[dict], np.ndarray]:
    """The label-article chunks and their vectors (small; built first by `make index`)."""
    if not (INDEX_DIR / "articles.npy").exists():
        raise FileNotFoundError(f"{INDEX_DIR} is missing; run `make index`")
    chunks = json.loads((INDEX_DIR / "articles.json").read_text())
    return chunks, np.load(INDEX_DIR / "articles.npy")


if __name__ == "__main__":
    import sys

    build_index(train_embeddings="--train-embeddings" in sys.argv)
