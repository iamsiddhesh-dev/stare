# technical walkthrough: talking points (about 5 to 6 minutes)

Face and screen, your own voice. These are points to say in your own words, not lines to read. Screen actions are in **bold**.

## before you press record

1. Open https://stare-law-api.onrender.com/health and wait until it says `"status":"ready"`.
2. Open https://stare-law.onrender.com and run the sample once, so it is warm and you know what will appear.
3. Browser: one window, zoom 100 to 110%, bookmarks bar hidden, notifications off.
4. Tabs in this order: landing, analyze, matters (`/app`), law packs (`/app/packs`), benchmark, the GitHub repository.
5. Terminal, in a copy of the repository where the setup in the README is already done: large font, `clear`. Run `make eval` once beforehand and leave the output on screen in a second terminal tab.

## 0:00 the problem (30 s)

**Landing page, top. Camera on you.**

- "Courts keep catching citations that do not exist. In 2026 India's Supreme Court set aside two tribunal orders that relied on them."
- "A confident answer you cannot check is not help. It is more work."
- "This is Stare. Stand by the source. I built it alone for this hackathon."

## 0:30 live demo (110 s)

**Analyze tab. Under "Try an example", click "Detention without review". Show the facts and the key date. Click "Analyze".**

- "Facts in plain words, and one date. The date decides which version of the law applies."

**Result appears. Point at the left list.**

- "Article 5 likely applies. 6 and 10 need review. And underneath: check Article 13 by hand, because Stare does not rank it, and it says so."

**Article 5. Point at the answer, click the small number 1, then 2.**

- "Every claim has a number. 1 is the Convention text. 2 is a real past case."
- "The model never writes a source. Code checks each number against the graph before you see it."

**Open "Why: the path".**

- "40 of the 50 most similar past cases alleged Article 5. Across all cases it is 18 percent. So this is far more than usual."

**Scroll to the precedents. Point at both sides.**

- "Similar cases where the claim succeeded, and where it failed. A lawyer needs both."

**Click Article 6.**

- "Here the model and the graph disagree, so Stare does not pretend. It asks a person to decide."

## 2:20 the date and the memory (30 s)

**Matters tab, open "Ilyin v. [Respondent State]", scroll to "Law Watch".**

- "The matter remembers what it relied on. The filing limit went from six months to four, and this matter is told."
- "The audit trail shows what was asked, which model, which graph, which sources."

**Optional, law packs tab: change the offence date from 30 Jun 2024 to 1 Jul 2024.**

- "Same engine, another law pack. One day changes which code applies. This one is a preview: statutes only."

## 2:50 how the graph is built (45 s)

**GitHub repository, README, the diagram.**

- "HydraDB stores the graph. SelfGraph writes it."
- "Articles, 175 concepts extracted from their text, 9,000 past cases with what was alleged and what was found, and rules with the dates they were valid from."
- "To answer: find similar cases, walk the graph to articles, count against the usual rate."
- **Show the Cypher query in the README.** "This is the main traversal."
- "Writes are idempotent: build it twice, same counts."

## 3:35 the benchmark (40 s)

**Show `bench/test_ids.json` on GitHub, then its commit history.**

- "Before building any system I froze 300 test cases. The ids are in git."
- "Tuning only on development cases. Each final system ran on the test once. Every run is logged, also the ones that lost."

## 4:15 the honest result (30 s)

**Benchmark page, top, then the "Every number" table.**

- "Model alone 82.1, my graph system 81.0, vector RAG 80.7."
- "These are level. On the official test split, the graph system matched a strong vector RAG baseline and the model alone, within noise. I publish it as it came out."
- "My explanation: the model already knows this law well."
- "What the graph gives is an answer you can check. And on my own small date check, built from the Protocol texts, it got 33 of 33 and RAG 21. That is not an independent benchmark, and the limits are written down."

## 4:45 reproduce it (20 s)

**Terminal tab with the finished `make eval` output. Then run `git diff --stat bench`, which should list no files.** On Windows it may print a line-ending warning; that is not a change. Do not use `git status` here: it flags the rewritten files for their line endings alone.

- "No API key. It rebuilds the tables from the cached answers, and nothing changes."
- "I ran this just before recording; it takes a while, so here is the output."

## 5:05 one hard problem (30 s)

**Camera on you, or `infra/hydradb.env` on screen.**

- "The free server has 512 MB for the database and the API. The API alone used about 480."
- "I measured each step: memory held after loading the model, arrays copied that could stay on disk, database caches sized for a big machine."
- "One fix made it slow, so I threw it out. It now peaks near 420, and builds exactly the same prompts as the benchmark."

## 5:35 close (10 s)

- "The demo and the code are linked below. It is a research tool, not legal advice. Thank you."

## if something goes wrong on camera

- The page says it is waking up: say "free server, it was asleep", pause the recording and resume.
- "The language model did not answer": the free model may be busy or out of requests. The six examples on the Analyze screen are answered from saved answers, so use one of them. Avoid typing new facts in the main take.
- To shorten to 4 minutes: drop the law pack step and the close of the demo at Article 6.
