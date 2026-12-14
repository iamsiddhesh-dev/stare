# 0016: the india pack uses two sources and errs towards "changed"

Date: 2026-12-14. Status: accepted.

## Context

The preview pack must say, for each IPC to BNS mapping, whether it is a renumbering or a change.
The chosen source (the BPR&D comparison PDF) is a table with free-text comments. Checking it
showed three limits: it has no list of deleted IPC sections, it omits IPC 143 and 376DA, and one
of its headings is wrong. Its pages also carry a copyright notice.

## Decision

- Parse the PDF from its drawn table borders, with `pypdf` (already a dependency). No model.
- Add the National Crime Records Bureau's section table as a second, official source: it
  cross-checks every pair, lists deletions and supplies the two missing sections. Each entry
  records how the two compare.
- `renumbered` needs positive evidence: the comment is wholly made of known no-change phrases,
  the mapping is one to one, and the official table does not flag the section. Anything the
  rules do not recognise is `changed`.
- Store facts, not the PDF's prose: `change_summary` is written by the build.

## Why not

- **One source only:** deletions would have to be inferred from gaps in the numbering, which
  would have reported IPC 143 (still law, in BNS 189(2)) as deleted.
- **A model that reads both Acts:** closer to a real comparison, but it costs quota, is not
  deterministic, and a confident wrong "unchanged" is the worst failure for this product.
- **Hand-labelling 550 rows:** not reviewable by anyone else and not reproducible.

## Consequences

Some rows marked `changed` are harmless redrafting, so a lawyer is sometimes sent to compare
texts needlessly. Errors present in both sources would pass through; the pack is labelled a
preview.
