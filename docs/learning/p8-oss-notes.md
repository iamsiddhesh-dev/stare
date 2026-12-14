# p8: upstream notes

- turned build friction into one upstream bug report, a repro and a small doc branch.
- concept: a filter can be answered by scanning and testing each row, or by an index lookup. the
  index wins when few rows match and can lose badly when half of them do.
- hard problem: every planned candidate turned out to be documented. the real finding came from
  timing two spellings of one query until only the position of the filter differed.

**q: why did the index make the query slower?**
a: it names the matching edges, then each one is fetched with separate reads. for half the graph
that is more work than one pass over it. the exact cause in hydradb is a guess we did not profile.

**q: why drop `entities.create` raising on a rerun, when it broke our script?**
a: the docs say `create` means "this must be new" and point to an upsert path for reruns. we had
picked the wrong call.

**q: why not send a code fix?**
a: we could not build or test the engine here, and an untested change is worse than a good report.
