# P4: the final test runs

**What we built.** A small driver that runs the frozen systems on the 300 frozen test cases in
alternating chunks of 25, logs every attempt, stops by itself when the free quota runs out, and
resumes from the answer cache. A report script rebuilds `bench/results/test.md` offline.

**The result, plainly.** On the headline (ECtHR-B micro-F1) the model alone scored 82.1,
graph_rag 81.0 and rag 80.7. No difference is significant: graph_rag minus rag is +0.3 (95%
interval -1.5 to +2.1) and graph_rag minus the model alone is -1.1 (-3.1 to +1.0). On dev rag had
led the model alone by 2.4; on test that gain did not appear. So the test gives no evidence that
either kind of retrieval improves this model's labels. What the graph adds is checkable evidence,
dated rules and a path for every candidate.

**The concept.** A held-out test set answers one question once. Because the config, the prompts,
the case ids and the reporting rules were all fixed first, a result you like and a result you
don't are equally believable. Both systems also scored lower than on dev: the test cases come
from later years than the training cases they retrieve from, and published fine-tuned models
drop on this split too.

**Hard problem.** 600 calls do not fit in one day of free quota, and a stop halfway could leave
one system scored on easier or more cases. Alternating chunks, the cache, and "a logged chunk is
never run again" solved it. One thing we caught late: the frozen ids are a random sample but
stored sorted, so a half-finished prefix would not have been random. Finishing all 300 removed
the problem.

**Interview questions.**
- Why a paired bootstrap? Both systems answer the same cases, so resampling cases and comparing
  within each resample removes the case-difficulty noise that two separate intervals keep.
- The intervals of 81.0 and 80.7 overlap; is that the test? No. The test is the interval of the
  difference on the same cases; separate intervals can overlap while the difference is clear.
- Why not try one more prompt after seeing the result? It would be tuning on test: the number
  would then describe our choices, not the system's accuracy on unseen cases.
