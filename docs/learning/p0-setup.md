# p0: foundations

- **built:** hydradb in docker, selfgraph talking to it, the ecthr data loader, the convention text split into articles, 300 frozen test ids, ci.
- **concept, idempotency:** running a load twice must leave the same graph. `MERGE` means "find it or create it"; a lone `CREATE` means "add one more", which quietly doubles every count.
- **concept, leakage:** the test cases are picked and committed before any system exists, so no result can influence which cases we are judged on.
- **hard problem:** hydradb accepts only part of cypher. even `MERGE (n {id: 1})` alone is rejected. we read its docs and the queries selfgraph itself sends, then proved each write shape by running it twice and counting.
- **watch out:** selfgraph stores every relation as a `RELATES` edge with the real type in a property, so our own queries over its data must filter on that property.

## interview questions

**why `MERGE` instead of `CREATE`?** a retried or repeated load must not duplicate edges; duplicates inflate the neighbour counts our retriever ranks by.

**why pin the dataset revision?** an upstream re-upload could reorder rows, and our frozen ids are positions.

**why is a chronological split honest?** the model is tested on cases decided after everything it learned from, which is what a lawyer actually faces.
