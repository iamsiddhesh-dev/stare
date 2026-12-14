# India preview pack: IPC to BNS

Which section applies to an offence, by the date it was committed, and whether the move from the
Indian Penal Code, 1860 (IPC) to the Bharatiya Nyaya Sanhita, 2023 (BNS) only renumbered the
provision or changed it.

This is a preview: **statutes only, no case law, no benchmark, not legal advice.**

## The date rule

The BNS came into force on **1 July 2024**. An offence committed before that day stays under the
IPC (the savings clause in BNS section 358); from that day the BNS applies.

A section number means nothing without its code: IPC 302 is murder, BNS 302 is about wounding
religious feelings. So a lookup always names the code being quoted.

```python
from core.packs.india import pack

pack.lookup("IPC", "420", "2024-06-30")["sections"]  # ['420']     the IPC still applies
pack.lookup("IPC", "420", "2024-07-01")["sections"]  # ['318(4)']  the BNS applies
pack.lookup("BNS", "103", "2024-01-01")["sections"]  # ['302']
```

The answer also carries `applies` (`IPC` or `BNS`), the matching `mappings` and `notes`. An empty
`sections` list always comes with a note saying why (deleted, new, not in force, or not in the
pack).

## Coverage

550 entries in `core/packs/india/mapping.json`:

| change type | count | meaning |
|---|---|---|
| renumbered | 306 | the sources record no change of substance |
| changed | 205 | merged, split, punishment changed, or wording changed |
| new | 21 | a BNS provision with no IPC counterpart |
| deleted | 18 | an IPC section with no BNS counterpart |

Entries are at the granularity of the source table (often a BNS sub-section), so these are counts
of mappings, not of sections. A changed entry can carry more than one kind: punishment 109,
wording 90, split 13, merged 10.

Every IPC section number from 1 to 511 is either in the pack or was repealed or omitted long
before the BNS (13, 15, 16, 56, 58, 59, 61, 62, 161-165, 226, 478, 480, 490, 492).

## Sources

1. *Correspondence Table and Comparison Summary of BNS to IPC*, Central Academy for Police
   Training, Bhopal (BPR&D), June 2024,
   [PDF](https://www.keralaprisons.gov.in/userfiles/act-and-rules/comparison_summary_BNS_to_IPC.pdf).
   The rows, headings and page numbers come from here. Its pages carry a copyright notice, so the
   PDF is not committed and its comments are not copied: every `change_summary` is written by the
   build from the facts it extracted.
2. *Corresponding Section Table of BNS and IPC*, National Crime Records Bureau,
   [Sankalan portal](https://ncrb.gov.in/uploads/SankalanPortal/SectionTableBNS.html). Used to
   cross-check every pair, to list deleted sections and to catch sections marked as changed.

The 18 deletions (plus 29A, below) match the list in the Rajasthan State Judicial Academy's
*Reference Material on New Criminal Laws, 2023*.

## How "renumbered" is decided

The rule leans one way on purpose: telling a lawyer that a changed provision is the same is the
costly mistake. A mapping is `renumbered` only if all of these hold:

- the source comment consists entirely of phrases known to leave the law alone ("no change",
  "included as a sub-section", "essence is the same", clause lettering, headings, drafting
  substitutions such as "denotes" to "means"); anything unrecognised counts as a change;
- the entry takes one IPC section, and that section goes to one BNS provision;
- the official table does not mark the whole BNS section as changed.

`core/packs/india/classify.py` holds the phrase list. No model is involved: the build is
deterministic.

## Where the two sources differ

| entry | difference | what the pack does |
|---|---|---|
| BNS 70(2) | the PDF omits IPC 376DA | adds it from the official table |
| BNS 189(2) | the PDF omits IPC 143 | adds it from the official table |
| BNS 2(8), 2(39) | the official table lists IPC 29A as deleted | keeps the PDF's mapping |
| BNS 5 explanation | the official table omits IPC 55A | keeps the PDF's mapping |
| BNS 178 | the PDF gives ranges; the official table omits 232, 247, 249 | keeps the PDF's ranges |
| BNS 87 | the PDF's heading is about ransom kidnapping | uses the official heading |

`official_table` on each entry records this (`agrees`, `adds_a_section`, `differs`).

## In HydraDB

`uv run python -m core.packs.india.load` writes the pack through SelfGraph into its own namespace,
`india-ipc-bns`: 1,088 nodes and 583 dated edges. Re-running it writes nothing new.

```
(ipc:420)  -[REPLACED_BY   {event_time: 2024-07-01}]-> (bns:318(4))
(ipc:124a) -[REPEALED_BY   {event_time: 2024-07-01}]-> (act:bns)
(bns:111)  -[INTRODUCED_BY {event_time: 2024-07-01}]-> (act:bns)
```

Read as of a date before 1 July 2024, none of these edges exist; BNS 106(2) has none at all,
because it was not brought into force. `load.relations_at(graph, "ipc:420", "2024-07-01")` reads
one section. In Cypher (SelfGraph stores every relation as `RELATES` with the type in `etype`, and
a node's id is a hash of the namespace and its string id):

```
MATCH (a:Entity)-[r:RELATES]->(b:Entity)
WHERE a.id = $id AND r.etype = 'REPLACED_BY' AND r.is_current = true
RETURN b.sid, r.doc
```

with `$id = selfgraph.stores.hydradb._sk("india-ipc-bns", "ipc:420")`.

## Rebuild

```
uv run python scripts/build_india_pack.py            # downloads into data/india/, rewrites mapping.json
uv run python scripts/build_india_pack.py --offline  # from the cached downloads
```

The build stops if the PDF is not the edition the parser was checked against. 20 rows are
spot-checked by hand in `tests/test_india_pack.py`.

## Limitations

- **Read both texts before relying on an entry.** The classification comes from the sources'
  comparison comments, not from a reading of the two Acts. Both sources have gaps (above), and
  there may be others that neither one reveals.
- "Renumbered" means no change of substance is recorded in these sources. Judicial
  interpretation, and definitions elsewhere in the new code, can still differ.
- Punishment tags say which kind of penalty changed, not by how much.
- No state amendments to the IPC or BNS.
- Not covered: the procedure and evidence codes (BNSS, BSA), so nothing here says which
  *procedure* governs a pending case.
- An offence that continues across 1 July 2024 needs legal judgement; the pack takes one date.
- The sources date from 2024. Later amendments, and any later commencement of BNS 106(2), are not
  reflected.
