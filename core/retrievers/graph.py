"""Graph retriever: candidate articles found by traversing the Stare graph in HydraDB.

Per question:
1. Seeds: the same TF-IDF neighbours the RAG baseline uses (``Retriever("tfidf").cases``),
   only more of them (``k_seeds``); RAG's top 5 are the first 5 seeds.
2. HydraDB traversal (Cypher over the SelfGraph namespace, see ``fetch``):
   - precedent route  ``Case -ALLEGES/VIOLATES-> Article`` from every seed case;
   - concept route    ``Concept -ENGAGES-> Article`` from the Convention concepts that occur in
     the facts (concepts SelfGraph extracted from the article texts);
   - rules            ``Article -ACCESSORY_TO-> Article`` and ``Article -CO_ALLEGED-> Article``.
3. Scoring (``score``, plain arithmetic over the returned paths): the similarity-weighted share
   of seeds alleging each article, divided by a threshold that grows with the article's base
   rate (``prior_b`` on the article node), so an article every case alleges (Article 6) needs
   more support than a rare one; plus a concept bonus and the two rules.

Every candidate carries a human-readable path and evidence ids (case ids, Convention source ids):
see ``Candidate`` below and docs/graph-output.md for the shape the API serves.
"""

import json
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from bench.metrics import LABELS
from core.graph import client
from core.graph.schema import NAMESPACE, article_eid, case_eid, concept_key, label_of, phrases
from core.prompts import TITLES
from core.retrievers.rag import Retriever, best_paragraph

# The frozen configuration, chosen LLM-free on the 800 dev cases outside the LLM sample
# (scripts/tune_graph.py, docs/adr/0009). bench/config.yaml repeats it; config wins at run time.
DEFAULTS = {
    "k_seeds": 50,
    "sim_power": 4,
    "alpha": 0.25,
    "threshold": 0.5,
    "concept_weight": 0.1,
    "co_alleged_weight": 0.0,
    "use_rules": False,
}


def _sk(eid: str) -> int:
    """SelfGraph's integer node id in HydraDB for a string entity id."""
    from selfgraph.stores.hydradb import _sk as surrogate

    return surrogate(NAMESPACE, eid)


def _props(doc: str | None) -> dict[str, Any]:
    if not doc:
        return {}
    data = json.loads(doc)
    return json.loads(data.get("properties_json") or "{}")


@cache
def _driver():
    return client.connect()


def _run(query: str, **params) -> list[dict[str, Any]]:
    return client.run(_driver(), query, **params)


@cache
def article_nodes() -> dict[str, dict[str, Any]]:
    """Static article properties read from the graph (title, base rates)."""
    ids = [_sk(article_eid(a)) for a in LABELS]
    rows = _run("MATCH (a:Entity) WHERE a.id IN $ids RETURN a.sid AS sid, a.doc AS doc", ids=ids)
    out = {label_of(r["sid"]): _props(r["doc"]) for r in rows}
    missing = [a for a in LABELS if "prior_b" not in out.get(a, {})]
    if missing:
        raise RuntimeError(f"graph has no base rates for {missing}; run `make graph`")
    return out


@cache
def concept_vocabulary() -> dict[str, list[str]]:
    """Normalised concept name -> concept entity ids, for the concepts that engage an article."""
    rows = _run(
        "MATCH (k:Entity)-[r:RELATES]->(a:Entity) WHERE r.ns = $ns AND r.etype = 'ENGAGES' "
        "AND r.is_current = true RETURN k.sid AS sid, k.name AS name",
        ns=NAMESPACE,
    )
    out: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        key = concept_key(r["name"] or "")
        if len(key) >= 3 and r["sid"] not in out[key]:
            out[key].append(r["sid"])
    return dict(out)


def concepts_in(facts: Sequence[str]) -> list[str]:
    """Concept ids whose name occurs in the facts as a whole phrase (same rule as the build)."""
    vocab = concept_vocabulary()
    max_words = max((len(k.split()) for k in vocab), default=1)
    found = phrases(" ".join(facts), max_words) & vocab.keys()
    return sorted({cid for key in found for cid in vocab[key]})


@dataclass
class Paths:
    """Raw traversal output for one question (what HydraDB returned)."""

    seeds: list[tuple[int, float]]
    alleges: dict[int, list[str]] = field(default_factory=dict)  # case id -> labels (task B)
    violates: dict[int, list[str]] = field(default_factory=dict)  # case id -> labels (task A)
    concepts: list[dict[str, Any]] = field(default_factory=list)  # concept -> article routes
    co_alleged: dict[tuple[str, str], dict] = field(default_factory=dict)
    accessory: set[str] = field(default_factory=set)  # articles that are ACCESSORY_TO others


# The precedent traversal, one relation type per query. The API shows this text to the user.
CASE_EDGES_QUERY = (
    "MATCH (c:Entity)-[r:RELATES]->(a:Entity) WHERE c.id IN $ids AND r.etype = $t "
    "AND r.is_current = true RETURN c.sid AS case_id, a.sid AS article"
)


def fetch(facts: Sequence[str], k_seeds: int, retriever: Retriever | None = None) -> Paths:
    """Run the traversal in HydraDB for one question."""
    retriever = retriever or Retriever("tfidf")
    seeds = retriever.cases(facts, k_seeds)
    paths = Paths(
        seeds=seeds, alleges={c: [] for c, _ in seeds}, violates={c: [] for c, _ in seeds}
    )
    ids = [_sk(case_eid(c)) for c, _ in seeds]
    for etype, target in (("ALLEGES", paths.alleges), ("VIOLATES", paths.violates)):
        rows = _run(CASE_EDGES_QUERY, ids=ids, t=etype)
        for r in rows:
            target[int(r["case_id"].split(":")[1])].append(label_of(r["article"]))
    found = concepts_in(facts)
    if found:
        rows = _run(
            "MATCH (k:Entity)-[r:RELATES]->(a:Entity) WHERE k.id IN $ids AND r.etype = 'ENGAGES' "
            "AND r.is_current = true "
            "RETURN k.sid AS concept, k.name AS name, a.sid AS article, r.doc AS doc",
            ids=[_sk(c) for c in found],
        )
        for r in rows:
            props = _props(r["doc"])
            label = label_of(r["article"])
            if label in LABELS and props.get("lift"):
                paths.concepts.append(
                    {
                        "concept": r["name"],
                        "id": r["concept"],
                        "article": label,
                        "lift": props["lift"],
                        "cases": props.get("cases"),
                        "source": props.get("source"),
                    }
                )
    arts = [_sk(article_eid(a)) for a in LABELS]
    for etype in ("CO_ALLEGED", "ACCESSORY_TO"):
        rows = _run(
            "MATCH (x:Entity)-[r:RELATES]->(y:Entity) WHERE x.id IN $ids AND r.etype = $t "
            "AND r.is_current = true RETURN x.sid AS x, y.sid AS y, r.doc AS doc",
            ids=arts,
            t=etype,
        )
        for r in rows:
            x, y = label_of(r["x"]), label_of(r["y"])
            if etype == "CO_ALLEGED":
                paths.co_alleged[x, y] = _props(r["doc"])
            else:
                paths.accessory.add(x)
    return paths


@dataclass
class Candidate:
    """One candidate article, as the LLM prompt and the API see it."""

    article: str
    title: str
    score: float  # >= 1.0 means the graph alone would predict it
    support: str  # "strong" | "moderate" | "weak"
    share_alleged: float  # similarity-weighted share of seed cases alleging it
    share_violated: float
    prior: float  # share of all training cases alleging it
    lift: float  # share_alleged / prior
    cases_alleging: int
    seeds: int
    path: str  # one human-readable line
    evidence: list[str]  # case:<id> and echr:<article> ids behind the path
    routes: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def score(paths: Paths, params: dict[str, Any]) -> list[Candidate]:
    """Turn traversal paths into ranked candidates (no I/O; also used for LLM-free tuning)."""
    p = {**DEFAULTS, **params}
    nodes = article_nodes()
    seeds = paths.seeds[: p["k_seeds"]]
    weights = {c: max(s, 1e-6) ** p["sim_power"] for c, s in seeds}
    total = sum(weights.values())
    share_b, share_a, backers = defaultdict(float), defaultdict(float), defaultdict(list)
    for c, _ in seeds:
        for a in paths.alleges.get(c, []):
            share_b[a] += weights[c] / total
            backers[a].append(c)
        for a in paths.violates.get(c, []):
            share_a[a] += weights[c] / total
    max_prior = max(nodes[a]["prior_b"] for a in LABELS)
    concept_routes = defaultdict(list)
    for route in paths.concepts:
        concept_routes[route["article"]].append(route)
    raw = {}
    for a in LABELS:
        threshold = p["threshold"] * (nodes[a]["prior_b"] / max_prior) ** p["alpha"]
        s = share_b[a] / threshold
        lifts = [r["lift"] for r in concept_routes[a] if r["lift"] > 1]
        if lifts and p["concept_weight"]:
            s += p["concept_weight"] * math.log(max(lifts))
        raw[a] = s
    if p["co_alleged_weight"]:
        boosted = dict(raw)
        for (x, y), props in paths.co_alleged.items():
            if raw.get(x, 0) >= 1 and props.get("lift", 0) > 1:
                boosted[y] = max(
                    boosted[y], raw[y] + p["co_alleged_weight"] * math.log(props["lift"])
                )
        raw = boosted
    rule_notes: dict[str, list[str]] = defaultdict(list)
    # ACCESSORY_TO is always shown as a path; use_rules also holds back a lone accessory article.
    for a in paths.accessory:
        if raw[a] > 0 or concept_routes[a]:
            others = [b for b in LABELS if b != a and raw[b] >= 1]
            note = f"Article {a} only applies together with another Convention right"
            if p["use_rules"] and raw[a] >= 1 and not others:
                raw[a] = min(raw[a], 0.99)  # needs a partner article to be predicted alone
                note += "; no partner article has strong support, so it is held back"
            elif others:
                note += f" (here: Article {', '.join(others)})"
            rule_notes[a].append(note)
    out = []
    for a in LABELS:
        prior = nodes[a]["prior_b"]
        n_back = len(backers[a])
        if raw[a] <= 0 and not concept_routes[a]:
            continue
        support = "strong" if raw[a] >= 1 else "moderate" if raw[a] >= 0.5 else "weak"
        top_cases = sorted(backers[a], key=lambda c: -weights[c])[:3]
        concepts = sorted(concept_routes[a], key=lambda r: -r["lift"])[:3]
        bits = [
            f"{n_back} of {len(seeds)} most similar past cases alleged it "
            f"(weighted {share_b[a]:.0%} vs {prior:.0%} of all cases, "
            f"lift {share_b[a] / prior:.1f}x)"
        ]
        if concepts:
            bits.append(
                "facts mention "
                + ", ".join(
                    f'"{r["concept"]}" (Convention text, lift {r["lift"]:.1f}x)' for r in concepts
                )
            )
        bits += rule_notes[a]
        evidence = [case_eid(c) for c in top_cases] + sorted(
            {r["source"] for r in concepts if r["source"]}
        )
        out.append(
            Candidate(
                article=a,
                title=TITLES[a],
                score=round(raw[a], 3),
                support=support,
                share_alleged=round(share_b[a], 4),
                share_violated=round(share_a[a], 4),
                prior=round(prior, 4),
                lift=round(share_b[a] / prior, 3),
                cases_alleging=n_back,
                seeds=len(seeds),
                path="; ".join(bits),
                evidence=evidence,
                routes={
                    "precedent": [
                        {"case": case_eid(c), "similarity": round(dict(seeds)[c], 4)}
                        for c in top_cases
                    ],
                    "concepts": concepts,
                    "rules": rule_notes[a],
                },
            )
        )
    out.sort(key=lambda c: -c.score)
    return out


def predict_from(cands: list[Candidate], violated_threshold: float = 0.5) -> dict[str, list[str]]:
    """LLM-free prediction: strong candidates are alleged; violated if most backers found it."""
    alleged = [c.article for c in cands if c.score >= 1]
    violated = [
        c.article
        for c in cands
        if c.article in alleged
        and c.share_alleged
        and c.share_violated / c.share_alleged >= violated_threshold
    ]
    return {"b": sorted(alleged, key=LABELS.index), "a": sorted(violated, key=LABELS.index)}


def evidence_table(paths: Paths, params: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per label article (all 10, also those no seed alleged): the graph's evidence in
    numbers, with no verdict. Shown to the model (``show="table"``) and to the user (P5)."""
    p = {**DEFAULTS, **params}
    nodes = article_nodes()
    seeds = paths.seeds[: p["k_seeds"]]
    weights = {c: max(s, 1e-6) ** p["sim_power"] for c, s in seeds}
    total = sum(weights.values())
    concepts = defaultdict(list)
    for route in paths.concepts:
        if route["lift"] > 1:
            concepts[route["article"]].append(route)
    rows = []
    for a in LABELS:
        backers = [c for c, _ in seeds if a in paths.alleges.get(c, [])]
        share = sum(weights[c] for c in backers) / total
        prior = nodes[a]["prior_b"]
        top = sorted(concepts[a], key=lambda r: -r["lift"])[:2]
        rows.append(
            {
                "article": a,
                "title": TITLES[a],
                "similar_alleging": len(backers),
                "seeds": len(seeds),
                "share_alleged": round(share, 4),
                "prior": round(prior, 4),
                "lift": round(share / prior, 3),
                "violated_among_them": sum(a in paths.violates.get(c, []) for c in backers),
                "concepts": [{"concept": r["concept"], "lift": r["lift"]} for r in top],
                "evidence": [case_eid(c) for c in sorted(backers, key=lambda c: -weights[c])[:3]]
                + sorted({r["source"] for r in top if r.get("source")}),
            }
        )
    return rows


TABLE_GUIDANCE = (
    "\nThe table counts how often similar past cases raised each article, next to how often all "
    "past cases raise it (a ratio above 1 means more often than usual). Counts are evidence, not "
    "answers: include an article only if the facts of THIS case show a complaint under it."
)


GUIDANCE = (
    "\nThe graph support is corrected for how common each article is: Article 6 is alleged in "
    "most past cases, so it needs more similar cases behind it than a rare article does. Decide "
    "from the facts of this case; use the candidates and past cases as evidence, not as answers."
)


class GraphRAG:
    """LLM system: the shared prompt skeleton with a graph context block."""

    uses_llm = True

    def __init__(
        self,
        k_cases: int = 5,
        snippet_chars: int = 500,
        max_candidates: int = 6,
        show: str = "all",
        k_articles: int = 0,
        **params,
    ):
        if show not in ("all", "strong", "table"):
            raise ValueError(f"unknown show {show!r}")
        # "all": strong, moderate and weak (lift >= 1) candidates; "strong": score >= 1 only;
        # "table": an evidence table for all 10 articles, no verdict (docs/adr/0011)
        self.show = show
        self.k_articles = k_articles  # Convention paragraphs, as rag shows them (0 = none)
        self.params = {**DEFAULTS, **params}
        self.k_cases = k_cases
        self.snippet_chars = snippet_chars
        self.max_candidates = max_candidates
        self.retriever = Retriever("tfidf")

    def run(self, facts: Sequence[str]) -> tuple[Paths, list[Candidate]]:
        paths = fetch(facts, self.params["k_seeds"], self.retriever)
        return paths, score(paths, self.params)

    def context(self, facts: Sequence[str]) -> tuple[str, dict[str, Any]]:
        if self.show == "table":
            return self._table_context(facts)
        paths, cands = self.run(facts)
        lines = [
            "CANDIDATE ARTICLES FROM THE LEGAL GRAPH (9,000 past judgments linked to the "
            "articles they alleged and the Convention concepts in the facts), strongest first:"
        ]
        # A weak candidate that is rarer among the neighbours than overall (lift < 1) is evidence
        # against the article, so it is not listed; concept routes still list it.
        shown = [c for c in cands if c.score >= 0.5 or c.lift >= 1 or c.routes["concepts"]]
        if self.show == "strong":
            shown = [c for c in cands if c.score >= 1]
        for c in shown[: self.max_candidates]:
            lines.append(f"- Article {c.article} ({c.title}): {c.support} support. {c.path}.")
        if not shown:
            lines.append("- none: no article has strong support from the graph")
        lines.append(
            "\nMOST SIMILAR PAST CASES (with the articles alleged and the articles found violated):"
        )
        for n, (case_id, sim) in enumerate(paths.seeds[: self.k_cases], start=1):
            alleged = ", ".join(sorted(paths.alleges[case_id], key=LABELS.index)) or "none"
            violated = ", ".join(sorted(paths.violates[case_id], key=LABELS.index)) or "none"
            lines.append(
                f"Case {n} (case:{case_id}, similarity {sim:.2f}): alleged: {alleged} | "
                f"found violated: {violated}"
            )
            if self.snippet_chars:
                lines.append(f'  Excerpt: "{best_paragraph(facts, case_id)[: self.snippet_chars]}"')
        lines.append(GUIDANCE)
        info = {
            "neighbours": [[c, round(s, 4)] for c, s in paths.seeds[: self.k_cases]],
            "candidates": [c.as_dict() for c in cands],
            "evidence_table": evidence_table(paths, self.params),  # for the UI, not the prompt
        }
        return "\n".join(lines), info

    def _cases_block(self, facts: Sequence[str], paths: Paths) -> list[str]:
        if not self.k_cases:
            return []
        lines = [
            "\nMOST SIMILAR PAST CASES (with the articles alleged and the articles found violated):"
        ]
        for n, (case_id, sim) in enumerate(paths.seeds[: self.k_cases], start=1):
            alleged = ", ".join(sorted(paths.alleges[case_id], key=LABELS.index)) or "none"
            violated = ", ".join(sorted(paths.violates[case_id], key=LABELS.index)) or "none"
            lines.append(
                f"Case {n} (case:{case_id}, similarity {sim:.2f}): alleged: {alleged} | "
                f"found violated: {violated}"
            )
            if self.snippet_chars:
                lines.append(f'  Excerpt: "{best_paragraph(facts, case_id)[: self.snippet_chars]}"')
        return lines

    def _table_context(self, facts: Sequence[str]) -> tuple[str, dict[str, Any]]:
        paths, cands = self.run(facts)
        rows = evidence_table(paths, self.params)
        k = rows[0]["seeds"] if rows else self.params["k_seeds"]
        lines = [
            "EVIDENCE FROM THE LEGAL GRAPH (9,000 past judgments). For each article: how many of "
            f"the {k} most similar past cases alleged it, how often all past cases allege it, "
            "and Convention concepts found in these facts.",
            "| article | similar cases alleging it | all past cases | ratio | found violated in "
            "| concepts in the facts |",
            "|---|---|---|---|---|---|",
        ]
        for r in rows:
            concepts = ", ".join(f'"{c["concept"]}"' for c in r["concepts"]) or "-"
            lines.append(
                f"| {r['article']} ({r['title']}) | {r['similar_alleging']} of {r['seeds']} "
                f"({r['share_alleged']:.0%}) | {r['prior']:.0%} | {r['lift']:.1f}x "
                f"| {r['violated_among_them']} | {concepts} |"
            )
        for a in sorted(paths.accessory):
            lines.append(
                f"Rule from the Convention text: Article {a} only applies together "
                "with another Convention right."
            )
        lines += self._cases_block(facts, paths)
        articles = []
        if self.k_articles:
            articles = self.retriever.articles(self.retriever.query_vectors(facts), self.k_articles)
            lines.append("\nRELEVANT CONVENTION TEXT:")
            for chunk in articles:
                lines.append(
                    f"Article {chunk['article']} ({TITLES[chunk['article']]}): {chunk['text']}"
                )
        lines.append(TABLE_GUIDANCE)
        info = {
            "neighbours": [[c, round(s, 4)] for c, s in paths.seeds[: self.k_cases]],
            "candidates": [c.as_dict() for c in cands],
            "evidence_table": rows,
            "articles": [c["id"] for c in articles],
        }
        return "\n".join(lines), info


class GraphVote:
    """No LLM: predict the strong candidates (the graph's counterpart of knn vote)."""

    uses_llm = False

    def __init__(self, violated_threshold: float = 0.5, **params):
        self.params = {**DEFAULTS, **params}
        self.violated_threshold = violated_threshold
        self.retriever = Retriever("tfidf")

    def predict(self, facts: Sequence[str]) -> tuple[dict[str, list[str]], dict[str, Any]]:
        paths = fetch(facts, self.params["k_seeds"], self.retriever)
        cands = score(paths, self.params)
        info = {
            "candidates": [c.as_dict() for c in cands],
            "evidence_table": evidence_table(paths, self.params),
        }
        return predict_from(cands, self.violated_threshold), info


def lift_words(lift: float) -> str:
    """Plain words for the lift bands (bands chosen LLM-free on dev, docs/adr/0012)."""
    if lift >= 1.2:
        return "more common than usual for cases like this"
    if lift >= 0.8:
        return "about as common as in all past cases"
    return "less common than usual for cases like this"


CHECK_LINE = (
    "An article that appears in the past cases but is not more common than usual for cases "
    "like this is weak evidence: include it only if the facts of this case show that complaint."
)


class GraphPlusRAG:
    """RAG's exact context block plus one compact graph-evidence block (P2c, docs/adr/0012).

    Nothing of RAG's context is removed or changed; the added block comes from the HydraDB
    traversal over a wider neighbourhood (the same TF-IDF seeds, RAG's 5 cases first): per
    article, how many of the k_seeds similar cases alleged it, its share in all training cases,
    the lift, the Article 14 accessory rule and concept routes.
    """

    uses_llm = True

    def __init__(
        self,
        variant: str = "flags",
        retriever: str = "tfidf",
        k_cases: int = 5,
        k_articles: int = 4,
        snippet_chars: int = 500,
        guidance: str = "v1",
        **params,
    ):
        from core.retrievers.rag import VectorRAG

        if variant not in ("flags", "check"):
            raise ValueError(f"unknown variant {variant!r}")
        self.variant = variant
        self.rag = VectorRAG(
            retriever=retriever,
            k_cases=k_cases,
            k_articles=k_articles,
            snippet_chars=snippet_chars,
            guidance=guidance,
        )
        self.k_cases = k_cases
        self.params = {**DEFAULTS, **params}

    def graph_block(self, paths: Paths) -> tuple[str, list[dict[str, Any]]]:
        rows = evidence_table(paths, self.params)
        shown_cases = {a for c, _ in paths.seeds[: self.k_cases] for a in paths.alleges[c]}
        keep = [
            r
            for r in rows
            if r["article"] in shown_cases or (r["lift"] >= 2 and r["share_alleged"] >= 0.15)
        ]
        k = rows[0]["seeds"] if rows else self.params["k_seeds"]
        lines = [
            f"GRAPH EVIDENCE (the {k} most similar past cases, aggregated in the legal graph; "
            "'usual' = share of all 9,000 past cases alleging the article):"
        ]
        for r in keep:
            line = (
                f"- Article {r['article']}: alleged in {r['similar_alleging']} of {k} similar "
                f"cases ({r['share_alleged']:.0%}), usual {r['prior']:.0%}: "
                f"{r['lift']:.1f}x, {lift_words(r['lift'])}."
            )
            if r["concepts"]:
                line += " Facts mention " + ", ".join(f'"{c["concept"]}"' for c in r["concepts"])
                line += " (Convention text)."
            lines.append(line)
        for a in sorted(paths.accessory & {r["article"] for r in keep}):
            lines.append(
                f"- Article {a} only applies together with another Convention right "
                "(Convention text)."
            )
        if self.variant == "check":
            lines.append(CHECK_LINE)
        return "\n".join(lines), keep

    def context(self, facts: Sequence[str]) -> tuple[str, dict[str, Any]]:
        context, info, _ = self.build(facts)
        return context, info

    def build(self, facts: Sequence[str]) -> tuple[str, dict[str, Any], Paths]:
        """The context block, its info, and the traversal behind it (for the API)."""
        rag_context, rag_info = self.rag.context(facts)
        paths = fetch(facts, self.params["k_seeds"], self.rag.retriever)
        if [c for c, _ in paths.seeds[: self.k_cases]] != [c for c, _ in rag_info["neighbours"]]:
            raise RuntimeError("graph seeds and rag neighbours differ")  # same retriever, same k
        block, shown = self.graph_block(paths)
        info = {
            **rag_info,
            "graph_block_articles": [r["article"] for r in shown],
            "evidence_table": evidence_table(paths, self.params),
        }
        return rag_context.rstrip() + "\n\n" + block, info, paths
