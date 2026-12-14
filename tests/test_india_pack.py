"""The India IPC -> BNS pack. Runs offline: no download and no HydraDB."""

import re
from collections import Counter
from pathlib import Path

import pytest

from core.packs.india import classify, load, ncrb, pack
from core.packs.india.parse import read_table

PDF = Path(__file__).resolve().parents[1] / "data" / "india" / "comparison_summary_BNS_to_IPC.pdf"
MAPPINGS = pack.load()["mappings"]
BY_BNS = {m["bns"]: m for m in MAPPINGS if m["bns"]}

# 20 rows read by hand from the source PDF, on a second extraction of its pages:
# (page, bns, ipc sections as the PDF prints them, change type)
SPOT_ROWS = [
    (1, "1(2)", [], "new"),
    (2, "2(8)", ["29", "29A"], "changed"),
    (4, "5", ["54", "55"], "changed"),
    (5, "8(6)", ["68", "69"], "changed"),
    (8, "63", ["375"], "changed"),
    (8, "65(2)", ["376AB"], "renumbered"),
    (9, "70(2)", ["376DB"], "changed"),
    (10, "86", ["498A"], "changed"),
    (11, "103(1)", ["302"], "renumbered"),
    (11, "103(2)", [], "new"),
    (12, "106(2)", [], "new"),
    (12, "111", [], "new"),
    (13, "116", ["320"], "changed"),
    (17, "152", [], "new"),
    (20, "189(2)", ["142"], "changed"),
    (30, "303(2)", ["379"], "changed"),
    (32, "318(4)", ["420"], "renumbered"),
    (33, "324(4)", ["427"], "changed"),
    (37, "356(2)", ["500"], "changed"),
    (37, "358", [], "new"),
]


@pytest.mark.parametrize("page,bns,ipc,change_type", SPOT_ROWS)
def test_spot_rows_match_the_pdf(page, bns, ipc, change_type):
    mapping = BY_BNS[bns]
    from_pdf = [r for r in mapping["ipc"] if r not in mapping["ipc_added_from_official"]]
    assert (mapping["source_page"], from_pdf, mapping["change_type"]) == (page, ipc, change_type)


def test_counts():
    assert Counter(m["change_type"] for m in MAPPINGS) == {
        "renumbered": 306,
        "changed": 205,
        "new": 21,
        "deleted": 18,
    }


def test_every_mapping_has_the_fields_and_agrees_with_its_type():
    for m in MAPPINGS:
        assert {"bns", "ipc", "subject", "change_type", "change_summary", "source_page"} <= set(m)
        assert m["subject"] and m["change_summary"]
        sections = {classify.section_of(r) for r in m["ipc"]}
        match m["change_type"]:
            case "renumbered":
                assert m["bns"] and len(sections) == 1 and not m["change_kinds"]
            case "changed":
                assert m["bns"] and m["ipc"] and m["change_kinds"]
            case "new":
                assert m["bns"] and not m["ipc"]
            case "deleted":
                assert m["bns"] is None and len(m["ipc"]) == 1


def test_no_ipc_section_is_lost():
    # repealed or omitted long before the BNS, so neither source lists them
    gone_before = {13, 15, 16, 56, 58, 59, 61, 62, 161, 162, 163, 164, 165, 226}
    gone_before |= {478, 480, 490, 492}
    listed = {int(re.match(r"\d+", ref)[0]) for m in MAPPINGS for ref in m["ipc"]}
    assert set(range(1, 512)) - listed == gone_before


def test_a_split_section_is_never_renumbered():
    for ref, labels in [("152", {"195(1)", "195(2)"}), ("498A", {"85", "86"})]:
        rows = [m for m in MAPPINGS if ref in m["ipc"]]
        assert {m["bns"] for m in rows} == labels
        assert {m["change_type"] for m in rows} == {"changed"}


@pytest.mark.parametrize(
    "comment",
    [
        "No change.",
        "IPC section is included as a sub-section in BNS sans heading.",
        "Formal changes but essence is same- 'insane person' is replaced by 'unsound mind'.",
        "Word “denotes” is replaced with “means”.",
    ],
)
def test_comments_that_record_no_change(comment):
    assert classify.residual(comment) == ""


@pytest.mark.parametrize(
    "comment",
    [
        "Imprisonment is increased from three years to seven years.",
        "Age of Consent: 15 years is replaced by 18 years in BNS.",
        "IPC section is included as a sub-section in BNS. “by any means” is added.",
        "Something the rules have never seen.",
    ],
)
def test_anything_else_counts_as_a_change(comment):
    assert classify.residual(comment)


def test_cell_reading():
    assert classify.ipc_refs("230 to 232, 489A") == ["230", "231", "232", "489A"]
    assert classify.ipc_refs("376(1) & 376(2)") == ["376(1)", "376(2)"]
    assert classify.ipc_refs("228A (1)/(2)") == ["228A(1)", "228A(2)"]
    assert classify.ipc_refs("23 Clause-1") == ["23"]
    assert classify.ipc_refs("171-I") == ["171I"]
    assert classify.bns_label("189(8)/ (9)") == "189(8)/(9)"
    assert classify.bns_label("197(1)d") == "197(1)(d)"


def test_official_table_reading():
    html = """<table>
      <tr><td>Bharatiya Nyaya Sanhita, 2023</td><td>Indian Penal Code, 1860</td></tr>
      <tr><td>CHAPTER V</td><td>CHAPTER XVI</td></tr>
      <tr><td>70. Gang rape. 70(1)</td><td>376D. Gang rape.</td></tr>
      <tr><td>70(2) (Below 18 years) (Change)</td><td>376DA.Punishment. 376DB. Punishment.</td></tr>
      <tr><td>111. Organised crime</td><td>New Section</td></tr>
      <tr><td>Deleted</td><td>377. Unnatural Offences</td></tr>
    </table>"""
    table = ncrb.parse(html)
    assert table.pairs == {(70, "376D"), (70, "376DA"), (70, "376DB")}
    assert table.labels[70, "376DA"] == "70(2)"
    assert table.changed == {70}
    assert table.deleted == {"377": "Unnatural Offences"}


def test_the_code_depends_on_the_offence_date():
    before, after = pack.lookup("IPC", "420", "2024-06-30"), pack.lookup("IPC", "420", "2024-07-01")
    assert (before["applies"], before["sections"]) == ("IPC", ["420"])
    assert (after["applies"], after["sections"]) == ("BNS", ["318(4)"])


def test_a_bns_section_quoted_for_an_older_offence_points_back():
    answer = pack.lookup("bns", "103(1)", "2024-01-01")
    assert (answer["applies"], answer["sections"]) == ("IPC", ["302"])


def test_the_same_number_means_different_things_in_each_code():
    assert pack.lookup("IPC", "302", "2025-01-01")["sections"] == ["103(1)"]
    assert pack.lookup("BNS", "302", "2025-01-01")["mappings"][0]["ipc"] == ["298"]


def test_split_deleted_new_and_unknown_sections():
    assert pack.lookup("IPC", "376", "2025-01-01")["sections"] == ["64", "65(1)"]
    assert pack.lookup("IPC", "376(3)", "2025-01-01")["sections"] == ["65(1)"]
    for code, section, day in [
        ("IPC", "377", "2025-01-01"),  # deleted
        ("BNS", "111", "2023-01-01"),  # new
        ("IPC", "161", "2025-01-01"),  # repealed long before, so not in the pack
    ]:
        answer = pack.lookup(code, section, day)
        assert answer["sections"] == [] and answer["notes"]


def test_the_provision_that_was_not_brought_into_force_is_never_offered():
    answer = pack.lookup("BNS", "106(2)", "2025-01-01")
    assert answer["sections"] == [] and "not been brought into force" in answer["notes"][0]


def test_section_spellings():
    assert pack.normalize_section("s. 376da") == "376DA"
    assert pack.normalize_section("IPC Section 125 (A)") == "125(a)"
    assert pack.bns_refs("351(2)/(3)") == ["351(2)", "351(3)"]
    with pytest.raises(ValueError):
        pack.normalize_section("murder")
    with pytest.raises(ValueError):
        pack.find("CrPC", "1")


def test_graph_facts_are_dated_and_one_edge_per_pair():
    entities, relations = load.facts(pack.load())
    ids = {e["id"] for e in entities}
    keys = [(r["from_entity"], r["type"], r["to_entity"]) for r in relations]
    assert len(keys) == len(set(keys))
    assert {r["event_time"] for r in relations} == {"2024-07-01"}
    assert all(r["from_entity"] in ids and r["to_entity"] in ids for r in relations)
    assert ("ipc:420", "REPLACED_BY", "bns:318(4)") in keys
    assert ("ipc:377", "REPEALED_BY", "act:bns") in keys
    assert not any("bns:106(2)" in (r["from_entity"], r["to_entity"]) for r in relations)


@pytest.mark.skipif(not PDF.exists(), reason="source PDF not downloaded")
def test_parser_still_reads_every_row_of_the_pdf():
    rows = read_table(PDF)
    assert len(rows) == 533
    assert rows[0].bns == "1(1)" and rows[-1].bns == "358"
