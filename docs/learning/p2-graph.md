# P2: the legal graph and the graph retriever

**What we built.** A graph in HydraDB, written through SelfGraph: 9,000 past ECtHR cases linked
to the articles they alleged and that were found violated, 23 Convention articles turned into
concept nodes by SelfGraph's LLM extraction, plus rule edges (Article 14 is accessory) and a
dated timeline (the filing limit went from six to four months). At question time we take the
same similar cases RAG uses, walk the graph from them in HydraDB, and return candidate articles,
each with a readable path ("27 of 50 similar cases alleged it, 2.8x more than usual") and the
ids of the cases and Convention text behind it.

**The concept.** A vector index finds similar documents; a graph lets you *count along edges*.
Counting how many similar cases allege each article, and dividing by how often that article is
alleged at all (its base rate), turns "Article 6 is everywhere" into "Article 6 is not unusual
here". That is the same idea as lift in market-basket analysis.

**The result, plainly.** Without an LLM, the graph beats plain neighbour voting (+2.2 micro-F1
on 1,000 dev cases, p=0.001). With the LLM, it ties RAG on task A and beats LLM-only on task A,
but loses to RAG on the headline (task B micro, −3.2 on 150 held-out dev cases). The model
followed the graph's candidate list too closely: most of its false positives were listed
candidates and most of its misses were articles left off the list. Lesson: give the model
evidence, not verdicts, unless the verdicts are better than the model.

We then tried that lesson as a prompt (an evidence table for all 10 articles, no verdicts) and
it did worse, so it stays in the UI for people, not in the prompt for the model. Where the graph
clearly wins is time: on 33 dated questions built from the official Protocol texts, reading each
rule "as of" the question's date gets 100%, while retrieval over the same texts gets 64%,
because the current Convention text says "four months" even for a 2019 decision. (That check is
our own and the graph's rules come from the same clauses, so it shows the idea, not a benchmark.)

Last, we kept RAG's prompt exactly and only added a short graph block ("alleged in 37 of 50
similar cases, usual 60%: about as common as usual"). It still lost 2 points: just naming an
article in the prompt nudges the model to add it. That is the frozen graph system for the test,
reported as is.

**Hard problem.** Our first rebuild was not idempotent: two steps wrote the same edges with
different properties, and SelfGraph keeps a new revision each time. Fix: one writer per edge,
written once with its final properties, and counts that look only at current edges.

**Interview questions.**
- Why tune on 800 dev cases and report on 200? So the cases the LLM is scored on played no part
  in choosing the parameters; otherwise the dev number is optimistic.
- Why divide by the base rate? An article alleged in 60% of all cases tells you little when it
  appears in 70% of neighbours; a 5% article in 40% of neighbours is strong evidence.
- Why did the Article 14 rule hurt? In the 10-label data, Article 14 is often paired with an
  article outside the label set, so "never alone" is false in this label space.
- What is valid time, and why store it? The date a rule applied in the world (here, the
  Protocols' entry-into-force dates). Stored on each edge, a read "as of 2021-08-01" returns the
  rule in force then; text retrieval only ever sees the latest wording.
