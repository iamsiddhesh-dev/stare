# p1: the eval harness and the baselines

- **built:** `make eval`, which reruns every dev number from a committed cache of llm answers with no api key; a scorer that matches the official lexglue one; and three systems: llm-only, label voting over similar cases (no llm), and vector rag (similar training cases with their labels plus convention text).
- **concept, a fair baseline:** the graph only counts if it beats the strongest honest alternative. so rag got the same model, prompt, fact budget and documents, and its knobs (k, prompt wording) were tuned on dev with every try logged, including the ones that made it worse.
- **concept, reproducibility:** every answer is stored under sha256(model + prompt + params). the code rebuilds the prompt, hashes it and reads the answer. a judge reruns the table offline and gets the same digits.
- **hard problem:** the cache silently missed on replay because `temperature` came from yaml as `0` in one place and from python as `0.0` in another, and json writes them differently, so the hash changed. we normalise whole numbers before hashing and a test now guards it.
- **numbers (200 dev cases, micro / macro f1):** llm-only b 83.7 / 86.1, a 72.1 / 61.8. rag b 86.1 / 80.9, a 75.7 / 68.9. rag wins on micro for both tasks (p about 0.03); its lower b macro is inside the noise (rare articles like 9 have only a handful of dev cases).
- **surprise:** giving the model more similar cases made it worse. it copied article 6 from neighbours (article 6 is in ~60% of all training cases). fewer neighbours (k=5) worked better than 10 or 20, and showing vote shares hurt.

## interview questions

**why predict both tasks in one call?** the free tier allows ~500 calls a day. one call per case halves the cost for every system equally, and "violated" must be a subset of "alleged" anyway.

**why bootstrap confidence intervals?** 200 cases is small. the interval shows how much a score would move on a different sample, so a 1-point gain inside overlapping intervals is not a real win. the paired bootstrap compares two systems on the same resampled cases.

**why does lexglue add a "none" column?** many ecthr-a cases have no violation. without it, predicting nothing for those cases would score as zero information; with it, a correct empty answer counts as a hit.
