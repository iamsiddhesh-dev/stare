"""The Stare legal graph: one SelfGraph namespace in HydraDB.

Node types (SelfGraph entities, label ``Entity`` in HydraDB, type in the entity doc):
- ``Article``  ``article:<id>`` (``article:6``, ``article:p1-1``), one per Convention article we
  index; properties ``prior_b`` / ``prior_a`` = share of training cases alleging / violating it.
- ``Case``     ``case:<n>`` one per LexGLUE ECtHR training case (n = position in the train split).
- ``Concept``  legal concepts SelfGraph extracted from the Convention text ("torture",
  "pre-trial detention", "peaceful assembly"); ids are SelfGraph's own.
- ``Protocol`` / ``Rule``  dated procedural law (Protocols 14 and 15, the filing time limit).

Relations (HydraDB ``RELATES`` edges, type in ``etype``):
- ``ALLEGES`` Case->Article, ``VIOLATES`` Case->Article (training labels, task B / task A).
- ``ENGAGES`` Concept->Article: the concept appears in that article's text (SelfGraph
  extraction), with evidence pointing at the article's source; property ``lift`` = how much
  more often training cases mentioning the concept allege the article than cases overall.
- ``ACCESSORY_TO`` Article->Article: the article only applies together with another
  Convention right (Article 14), derived from the extracted relations of its text.
- ``CO_ALLEGED`` Article->Article {p, lift}: P(target alleged | source alleged) in training.
- ``IN_FORCE`` / ``SETS`` Protocol->Rule with ``event_time``; the filing limit is a Rule with
  ``max_count`` 1, so the 4-month limit supersedes the 6-month one and ``as_of`` reads either.
"""

NAMESPACE = "stare"
EXTRACTION_MODEL = "gemini-3.1-flash-lite"  # separate free quota; build cost, not a benchmark call

# The Convention texts SelfGraph extracts: Section I (the rights), the admissibility articles
# and Protocol No. 1. Articles 19-51 (the Court's organisation) would only add noise concepts.
CONVENTION_SOURCES = [str(n) for n in range(1, 19)] + ["34", "35", "P1-1", "P1-2", "P1-3"]


def article_eid(article: str) -> str:
    return f"article:{article.lower()}"


def case_eid(case_id: int) -> str:
    return f"case:{case_id}"


def label_of(eid: str) -> str:
    """``article:p1-1`` -> ``P1-1``; ``article:6`` -> ``6``."""
    return eid.split(":", 1)[1].upper()


# Guidance and type catalog for SelfGraph's extraction of the Convention text.
SCHEMA = {
    "entities": [
        {"name": "Article", "description": "an article of the Convention, named 'Article N'"},
        {
            "name": "Concept",
            "description": "a legal concept, protected interest, prohibited act or situation "
            "named in the text, e.g. 'torture', 'pre-trial detention', 'trade union'",
        },
        {"name": "Right", "description": "a right or freedom the article protects"},
    ],
    "relations": [
        {"type": "PROTECTS", "from": {"types": ["Article"]}, "to": {"types": ["Right"]}},
        {"type": "PROHIBITS", "from": {"types": ["Article"]}, "to": {"types": ["Concept"]}},
        {"type": "COVERS", "from": {"types": ["Article"]}, "to": {"types": ["Concept"]}},
        {"type": "PERMITS_RESTRICTION", "from": {"types": ["Article"]}, "to": {"types": []}},
        {"type": "APPLIES_WITH", "from": {"types": ["Article"]}, "to": {"types": []}},
    ],
}

INSTRUCTIONS = {
    "entities": "The text is one article of the European Convention on Human Rights. Name the "
    "article itself as 'Article N' (or 'Article N of Protocol No. 1'). Extract the legal "
    "concepts a lawyer would use to recognise a complaint under it, as short lowercase noun "
    "phrases (e.g. 'detention', 'fair hearing', 'religion', 'possessions'). Skip generic words.",
    "relations": "Relate the article to the concepts and rights it protects, prohibits or "
    "covers. If the article only secures other rights of the Convention (it cannot be breached "
    "on its own), add an APPLIES_WITH relation from the article to 'rights and freedoms set "
    "forth in this Convention'.",
}


def words(text: str) -> list[str]:
    import re

    return re.findall(r"[a-z0-9]+", text.lower())


def concept_key(name: str) -> str:
    """Normalised concept name: lowercase words joined by one space ("Pre-trial detention" ->
    "pre trial detention"). Matching facts against the same form keeps build and query equal."""
    return " ".join(words(name))


def phrases(text: str, max_words: int = 6) -> set[str]:
    """Every run of 1..max_words consecutive words in the text, normalised like concept_key."""
    w = words(text)
    return {" ".join(w[i : i + n]) for n in range(1, max_words + 1) for i in range(len(w) - n + 1)}
