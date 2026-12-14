# P5b: the India preview pack

**What we built.** A second law pack: IPC to BNS. Give it a section, its code and the date of the
offence, and it says which code applies, where the section went, and whether it only changed
number (306 entries), changed in substance (205), is new (21) or was deleted (18).

**The concept.** *Valid time*: a fact in the graph carries the date from which it is true. The
`REPLACED_BY` edge is dated 1 July 2024, so reading the graph as of 30 June shows no
replacement and the old code still stands. No separate "old" and "new" databases.

**A hard problem.** The source is a PDF, and its table is only lines and floating text. Splitting
on spacing merged and split rows. The fix was to read the drawn borders: thin rectangles give the
exact cells. Then a second source (the official NCRB table) showed the PDF had silently left out
two sections. A pipeline that only trusted its input would have called one of them deleted.

**Interview questions**

1. *Why does the lookup make the caller name the code?* Because numbers are reused: IPC 302 is
   murder, BNS 302 is about religious feelings. Guessing would be confidently wrong.
2. *How do you know the "renumbered" label is safe?* It is the hardest label to get: known
   no-change phrases only, one to one, not flagged by the official table. Unknown means changed.
3. *Why is the load safe to re-run?* Nodes and edges have stable ids, so SelfGraph upserts them;
   a second load left the counts at 1,088 and 583.
