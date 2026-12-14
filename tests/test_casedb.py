"""The exported case store reads like the dataset rows it replaces."""

from core.data import casedb


def test_round_trip_by_id_and_as_a_column(tmp_path):
    facts = [["1. He was arrested.", "2. Ünïcode “quotes”."], [], ["3. Later."]]
    path = tmp_path / "cases.sqlite"
    assert casedb.write(path, facts) == 3
    rows = casedb.CaseDB(path)
    assert [rows[i]["text"] for i in range(3)] == facts
    assert list(rows["text"]) == facts
