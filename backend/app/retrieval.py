"""One question's retrieval: exactly the frozen ``graph_rag`` system, plus what the UI shows.

The context block, and so the prediction prompt, is built by ``GraphPlusRAG`` with the settings
in bench/config.yaml, so the product runs the system that was benchmarked. A test on a
development case checks that the prompt is byte for byte the benchmark's.
"""

from collections.abc import Callable
from dataclasses import dataclass

import yaml

from backend.app import ROOT
from core.data.convention import load_articles
from core.embed import article_index, clean_paragraph, embed, train_labels
from core.prompts import truncate_facts
from core.retrievers import graph as G
from core.retrievers import rag as R


@dataclass
class Retrieved:
    facts: list[str]  # truncated to the benchmark's budget
    context: str
    paths: G.Paths
    candidates: list[G.Candidate]
    table: list[dict]
    excerpt: Callable[[int], str]  # the paragraph of a past case closest to these facts
    passage: Callable[[str], tuple[str | None, str]]  # (paragraph number, text) of an article


def config() -> dict:
    return yaml.safe_load((ROOT / "bench" / "config.yaml").read_text(encoding="utf-8"))


class GraphRetrieval:
    def __init__(self):
        cfg = config()
        self.max_chars = cfg["facts_max_chars"]
        self.system = G.GraphPlusRAG(**cfg["systems"]["graph_rag"])

    def warm(self) -> None:
        """Load every index, the embedding model and the static parts of the graph."""
        R.tfidf_index()
        article_index()
        embed(["warm up"])
        train_labels()
        R._train_rows()
        G.article_nodes()
        G.concept_vocabulary()
        load_articles()

    def __call__(self, paragraphs: list[str]) -> Retrieved:
        facts = truncate_facts(paragraphs, self.max_chars)
        context, info, paths = self.system.build(facts)
        candidates = G.score(paths, self.system.params)
        vectorizer, _ = R.tfidf_index()
        query = vectorizer.transform(["\n".join(clean_paragraph(p) for p in facts)])

        def closest(texts: list[str]) -> int:
            return int((vectorizer.transform(texts) @ query.T).toarray().ravel().argmax())

        def excerpt(case_id: int) -> str:
            # as core.retrievers.rag.best_paragraph, with the query vectorised once
            all_paragraphs = [clean_paragraph(p) for p in R.train_facts(case_id)]
            long = [p for p in all_paragraphs if len(p) > 40] or all_paragraphs
            return long[closest(long)]

        def passage(article: str) -> tuple[str | None, str]:
            chunks = [c for c in article_index()[0] if c["article"] == article]
            if not chunks:  # an article outside the 10 labels: its whole text
                text = next(a["text"] for a in load_articles() if a["id"] == article)
                return None, text
            text = chunks[closest([c["text"] for c in chunks])]["text"]
            number, _, rest = text.partition(". ")
            if len(chunks) > 1 and number.isdigit():
                return number, rest
            return None, text

        return Retrieved(
            facts=facts,
            context=context,
            paths=paths,
            candidates=candidates,
            table=info["evidence_table"],
            excerpt=excerpt,
            passage=passage,
        )
