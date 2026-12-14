"""Vector RAG baseline: similar training cases with their gold labels plus Convention text.

The strongest honest version we could build (plan, "Fairness rules"): the LLM sees the top-k
most similar training cases, each with the articles alleged and found violated and its most
relevant paragraph, plus the top-k Convention paragraphs closest to the facts.

Case retrieval is pluggable (`tfidf`, `bge` or `hybrid`), chosen on dev by label-voting F1
with no LLM calls (scripts/tune_retrieval.py, docs/adr/0004). P2's graph system starts from the
same seed cases, so a better retriever here also helps the system that has to beat it.
"""

import os
from collections.abc import Sequence
from functools import cache
from typing import Any

import numpy as np

from bench.metrics import LABELS
from core.embed import (
    INDEX_DIR,
    article_index,
    clean_paragraph,
    embed,
    load_index,
    sample_paragraphs,
    train_labels,
)
from core.prompts import TITLES

TFIDF_PATH = INDEX_DIR / "tfidf.joblib"


@cache
def _train_rows():
    from core.data import casedb

    if casedb.CASES_DB.exists():  # the exported facts a server ships with (no dataset library)
        return casedb.CaseDB()
    from core.data import ecthr

    return ecthr._dataset("b", "train")  # memory-mapped arrow table, random access by id


def train_facts(case_id: int) -> list[str]:
    return list(_train_rows()[int(case_id)]["text"])


@cache
def tfidf_index():
    """TF-IDF over the full facts of every training case (fitted once, saved to data/index)."""
    import joblib

    if TFIDF_PATH.exists():
        # On a small server the arrays stay in the file and are paged in as they are read.
        return joblib.load(
            TFIDF_PATH, mmap_mode="r" if os.environ.get("STARE_LOW_MEMORY") else None
        )
    from sklearn.feature_extraction.text import TfidfVectorizer

    docs = ["\n".join(clean_paragraph(p) for p in facts) for facts in _train_rows()["text"]]
    vectorizer = TfidfVectorizer(
        sublinear_tf=True,
        ngram_range=(1, 2),
        min_df=5,
        max_df=0.5,
        max_features=100_000,
        stop_words="english",
        dtype=np.float32,
    )
    matrix = vectorizer.fit_transform(docs)
    del docs
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump((vectorizer, matrix), TFIDF_PATH)
    return vectorizer, matrix


class Retriever:
    """Finds similar training cases and the Convention paragraphs closest to a case's facts."""

    def __init__(self, retriever: str = "tfidf", pool: int = 100):
        if retriever not in ("tfidf", "bge", "hybrid"):
            raise ValueError(f"unknown retriever {retriever!r}")
        self.kind = retriever
        self.pool = pool

    def query_vectors(self, facts: Sequence[str]) -> np.ndarray:
        """bge vectors of the query's sampled paragraphs (same sampling as the index)."""
        texts = [clean_paragraph(facts[i]) for i in sample_paragraphs(facts)]
        return embed(texts) if texts else np.zeros((1, 384), dtype=np.float32)

    def _tfidf_scores(self, facts: Sequence[str]) -> np.ndarray:
        vectorizer, matrix = tfidf_index()
        q = vectorizer.transform(["\n".join(clean_paragraph(p) for p in facts)])
        return (matrix @ q.T).toarray().ravel()

    def _bge_scores(self, qvecs: np.ndarray) -> np.ndarray:
        q = qvecs.mean(axis=0)
        q /= np.linalg.norm(q) + 1e-12
        return load_index()["case_vecs"] @ q

    def cases(self, facts: Sequence[str], k: int, qvecs: np.ndarray | None = None):
        """Top-k (case id, score) pairs, best first."""
        if self.kind == "tfidf":
            scores = self._tfidf_scores(facts)
        else:
            if qvecs is None:
                qvecs = self.query_vectors(facts)
            scores = self._bge_scores(qvecs)
            if self.kind == "hybrid":  # reciprocal rank fusion of the two rankings
                fused = np.zeros_like(scores)
                for s in (scores, self._tfidf_scores(facts)):
                    top = np.argsort(-s)[: self.pool]
                    fused[top] += 1.0 / (60 + np.arange(1, len(top) + 1))
                scores = fused
        top = np.argsort(-scores, kind="stable")[:k]
        return [(int(i), float(scores[i])) for i in top]

    def articles(self, qvecs: np.ndarray, k: int) -> list[dict[str, Any]]:
        """Top-k Convention paragraphs by best match against any query paragraph."""
        chunks, vecs = article_index()
        sims = (qvecs @ vecs.T).max(axis=0)
        top = np.argsort(-sims, kind="stable")[:k]
        return [dict(chunks[i], score=float(sims[i])) for i in top]


def best_paragraph(query: Sequence[str], case_id: int) -> str:
    """The neighbour's paragraph most similar to the query (TF-IDF cosine)."""
    vectorizer, _ = tfidf_index()
    paragraphs = [clean_paragraph(p) for p in train_facts(case_id)]
    paragraphs = [p for p in paragraphs if len(p) > 40] or paragraphs
    q = vectorizer.transform(["\n".join(clean_paragraph(p) for p in query)])
    sims = (vectorizer.transform(paragraphs) @ q.T).toarray().ravel()
    return paragraphs[int(np.argmax(sims))]


def vote(case_ids: Sequence[int], scores: Sequence[float], task: str) -> dict[str, float]:
    """Similarity-weighted share of neighbours carrying each label for task "a" or "b"."""
    cases = train_labels()
    weights = np.clip(np.asarray(scores, dtype=np.float64), 1e-6, None)
    totals = dict.fromkeys(LABELS, 0.0)
    for case_id, w in zip(case_ids, weights, strict=True):
        for label in cases[case_id][f"labels_{task}"]:
            totals[label] += w
    return {label: totals[label] / weights.sum() for label in LABELS}


# The closing line of the context block. v2 was added after the first dev grid showed the model
# copying Article 6 from neighbours (it is alleged in ~60% of training cases).
GUIDANCE = {
    "v1": "\nThe past cases show how similar facts were classified; decide from the facts of "
    "this case.",
    "v2": "\nThe past cases show how similar facts were classified, but each past case had its "
    "own complaints: an article that appears in many of them (Article 6 appears in most cases) "
    "is not evidence by itself. Include an article only if the facts of THIS case show a "
    "complaint under it. Use the past cases mostly to judge which complaints the Court upheld.",
}


def _fmt(labels: Sequence[str]) -> str:
    return ", ".join(labels) if labels else "none"


class VectorRAG:
    uses_llm = True

    def __init__(
        self,
        retriever: str = "tfidf",
        k_cases: int = 10,
        k_articles: int = 4,
        snippet_chars: int = 500,
        show_votes: bool = False,
        guidance: str = "v1",
    ):
        if guidance not in GUIDANCE:
            raise ValueError(f"unknown guidance {guidance!r}")
        self.guidance = guidance
        self.retriever = Retriever(retriever)
        self.k_cases = k_cases
        self.k_articles = k_articles
        self.snippet_chars = snippet_chars
        self.show_votes = show_votes

    def context(self, facts: Sequence[str]) -> tuple[str, dict[str, Any]]:
        qvecs = self.retriever.query_vectors(facts)
        neighbours = self.retriever.cases(facts, self.k_cases, qvecs)
        cases = train_labels()
        lines = [
            "SIMILAR PAST CASES (earlier judgments of the Court, with the articles the applicant "
            "alleged and the articles the Court found violated):"
        ]
        for n, (case_id, score) in enumerate(neighbours, start=1):
            case = cases[case_id]
            lines.append(
                f"Case {n} (similarity {score:.2f}): alleged: {_fmt(case['labels_b'])} | "
                f"found violated: {_fmt(case['labels_a'])}"
            )
            if self.snippet_chars:
                snippet = best_paragraph(facts, case_id)[: self.snippet_chars]
                lines.append(f'  Excerpt: "{snippet}"')
        if self.show_votes:
            ids, scores = [c for c, _ in neighbours], [s for _, s in neighbours]
            for task, name in (("b", "alleged"), ("a", "found violated")):
                shares = vote(ids, scores, task)
                ranked = sorted((s, a) for a, s in shares.items() if s > 0)[::-1]
                summary = ", ".join(f"{a} ({s:.0%})" for s, a in ranked) or "none"
                lines.append(f"Weighted share of these cases with each article {name}: {summary}")
        articles = self.retriever.articles(qvecs, self.k_articles) if self.k_articles else []
        if articles:
            lines.append("\nRELEVANT CONVENTION TEXT:")
            for chunk in articles:
                lines.append(
                    f"Article {chunk['article']} ({TITLES[chunk['article']]}): {chunk['text']}"
                )
        lines.append(GUIDANCE[self.guidance])
        info = {
            "neighbours": [[c, round(s, 4)] for c, s in neighbours],
            "articles": [c["id"] for c in articles],
        }
        return "\n".join(lines), info


class KNNVote:
    """No LLM: predict every label whose weighted vote share reaches the threshold."""

    uses_llm = False

    def __init__(self, retriever: str = "tfidf", k_cases: int = 10, threshold: float = 0.4):
        self.retriever = Retriever(retriever)
        self.k_cases = k_cases
        self.threshold = threshold

    def predict(self, facts: Sequence[str]) -> tuple[dict[str, list[str]], dict[str, Any]]:
        neighbours = self.retriever.cases(facts, self.k_cases)
        ids, scores = [c for c, _ in neighbours], [s for _, s in neighbours]
        out = {}
        for task in ("a", "b"):
            shares = vote(ids, scores, task)
            out[task] = [label for label in LABELS if shares[label] >= self.threshold]
        return out, {"neighbours": [[c, round(s, 4)] for c, s in neighbours]}
