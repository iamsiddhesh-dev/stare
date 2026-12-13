import json

import pytest

from bench import freeze_test_ids
from core.data import ecthr

NAMES = ["2", "3", "5", "6", "8", "9", "10", "11", "14", "P1-1"]


def test_to_cases_names_labels_and_numbers_rows():
    rows = [
        {"text": ["fact one", "fact two"], "labels": [1, 9]},
        {"text": ["fact three"], "labels": []},
    ]

    assert ecthr.to_cases(rows, NAMES) == [
        {"id": 0, "facts": ["fact one", "fact two"], "labels": ["3", "P1-1"]},
        {"id": 1, "facts": ["fact three"], "labels": []},
    ]


def test_load_split_rejects_unknown_names():
    with pytest.raises(ValueError):
        ecthr.load_split("c", "test")
    with pytest.raises(ValueError):
        ecthr.load_split("a", "validation")


def test_frozen_ids_are_the_seeded_sample():
    frozen = json.loads(freeze_test_ids.OUTPUT.read_text(encoding="utf-8"))

    assert frozen["revision"] == ecthr.REVISION
    assert frozen["count"] == len(set(frozen["ids"])) == freeze_test_ids.COUNT
    assert frozen["ids"] == freeze_test_ids.sample_ids(frozen["split_size"])
