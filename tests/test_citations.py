"""The citation guarantee: what the model writes is shown only if every reference resolves."""

from backend.app.citations import Allowed, clean, markers, sentences

FACTS = "He was held under Article 125 of the Penal Code. Application no. 123/45 is pending."


def allowed(**changes):
    values = {
        "records": [
            {"n": 1, "kind": "convention", "id": "echr:5", "text": "Right to liberty."},
            {"n": 2, "kind": "case", "id": "case:42", "text": "He was detained."},
        ],
        "cases": {42},
        "articles": {"1", "5", "6", "10", "35"},
        "protocols": {"1", "14", "15"},
        "facts": FACTS,
    }
    return Allowed(**{**values, **changes})


def test_a_clean_answer_is_untouched():
    text = "Detention without review engages Article 5 § 4 [1]. A similar case is [2]."
    out = clean(text, allowed())
    assert out.text == text and not out.hidden


def test_a_number_with_no_source_loses_its_marker():
    out = clean("Liberty was interfered with [1][9].", allowed())
    assert out.text == "Liberty was interfered with [1]."
    assert [h["ref"] for h in out.hidden] == ["[9]"]
    both = clean("It was unlawful [7, 2].", allowed())
    assert both.text == "It was unlawful [2]." and both.hidden[0]["ref"] == "[7]"


def test_sentences_with_invented_references_are_removed():
    text = (
        "Detention engages Article 5 [1]. This follows LexGLUE #91277 exactly. "
        "See Smith v. Jones [1]. The Court held so in application no. 4451/09. "
        "It was settled in [2019] UKSC 5. Article 99 also applies. Protocol No. 16 adds more."
    )
    out = clean(text, allowed())
    assert out.text == "Detention engages Article 5 [1]."
    refs = " | ".join(h["ref"] for h in out.hidden)
    invented = ("91277", "Smith v. Jones", "4451/09", "UKSC", "Article 99", "Protocol No. 16")
    for part in invented:
        assert part in refs


def test_a_case_in_the_graph_but_not_among_the_sources_cannot_be_cited():
    out = clean("As in LexGLUE #43, the detention was long.", allowed())
    assert out.text is None and out.hidden


def test_the_users_own_references_are_not_citations_of_ours():
    text = "The charge under Article 125 was never reviewed [1]. Application 123/45 is pending."
    out = clean(text, allowed())
    assert out.text == text and not out.hidden


def test_article_lists_sections_and_durations():
    text = "Articles 5 and 6 are engaged [1]. Article 5, 14 months on, still applies [2]."
    assert clean(text, allowed()).text == text
    assert clean("Articles 5 and 13 are engaged.", allowed()).text is None


def test_abbreviations_do_not_split_sentences():
    text = "In Doe v. Roe, no. 12 applies. See Art. 5 [1]."
    assert sentences(text) == ["In Doe v. Roe, no. 12 applies.", "See Art. 5 [1]."]
    assert markers("a [1][2, 3] b") == {1, 2, 3}


def test_empty_text():
    assert clean(None, allowed()).text is None
    assert clean("  ", allowed()).hidden == []
