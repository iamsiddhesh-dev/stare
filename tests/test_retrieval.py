import pytest

from core import embed


def test_sample_paragraphs_spreads_evenly_and_skips_empty():
    facts = [f"{i}.  paragraph {i}" for i in range(20)]
    picks = embed.sample_paragraphs(facts, n=5)
    assert picks[0] == 0 and picks[-1] == 19 and len(picks) == 5
    assert embed.sample_paragraphs(["a", "  ", "b"], n=8) == [0, 2]


def test_clean_paragraph_drops_court_numbering():
    assert embed.clean_paragraph("12.  The applicant was born in 1970.") == (
        "The applicant was born in 1970."
    )


def test_vote_weights_neighbours_by_similarity(monkeypatch):
    from core.retrievers import rag

    labels = [
        {"labels_a": ["6"], "labels_b": ["6"]},
        {"labels_a": [], "labels_b": ["3", "6"]},
        {"labels_a": [], "labels_b": ["3"]},
    ]
    monkeypatch.setattr(rag, "train_labels", lambda: labels)
    shares = rag.vote([0, 1, 2], [0.5, 0.3, 0.2], "b")
    assert shares["6"] == pytest.approx(0.8)
    assert shares["3"] == pytest.approx(0.5)
    assert shares["5"] == 0
    assert rag.vote([0, 1], [1.0, 1.0], "a")["6"] == pytest.approx(0.5)
